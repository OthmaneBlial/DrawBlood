"""Measure fresh GUI processes on one Mac. See bench/README.md for setup and limits."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from pages import digest

# Keep Electron framework and profile symlinks out of Blood's package scanner.
TOOLS = Path.home() / "Library/Caches/DrawBlood/bench"
APPS = {
    "drawblood": Path("build/DrawBlood.app"),
    "drawio": TOOLS / "draw.io-33.0.9/draw.io.app",
    "diacraft": TOOLS / "diacraft-0.3.0-macos-arm64/DiaCraft.app",
}
FILES = {
    "real": Path("build/real/blog/automated-layouts.drawio"),
    "medium": Path("build/grid-10k.drawio"),
    "large": Path("build/grid.drawio"),
    "compressed": Path("build/grid-z.drawio"),
}


def trial(app, source, output, extended):
    bundle = APPS[app]
    exe = (bundle / "Contents" / "MacOS" / bundle.stem).resolve(strict=True)
    if subprocess.run(["pgrep", "-x", exe.name], stdout=subprocess.DEVNULL).returncode == 0:
        raise RuntimeError(f"Close the existing {exe.name} instance before measuring")
    command = ["build/meter", exe, source.resolve(strict=True)]
    if app == "drawio":
        profile = TOOLS / "meter-profile"
        profile.mkdir(exist_ok=True)
        config = profile / "config.json"
        if not config.exists():
            config.write_text('{"dontCheckUpdates":true}\n')
        command.append(f"--user-data-dir={profile}")
    env = dict(os.environ, SNAPSHOT=str(output), EXTENDED=str(int(extended)))
    result = json.loads(subprocess.check_output(command, env=env))
    result["executable_sha256"] = digest(exe).hex()
    if result["status"] == "ok":
        assert 0 < result["first_ms"] <= result["probe_ms"] <= result["response_ms"]
        assert result["sent"] == 60 and result["samples"] > 0 and result["peak_rss"] > 0
        assert result["window"]["width"] == 1180 and result["window"]["height"] == 760
        assert result["changes_ms"] == sorted(result["changes_ms"])
        assert all(Path(f"{output}-{i}.png").is_file() for i in (0, 1))
        if not result["probe_front"] or result["front_steps"] < result["sent"]:
            result["status"] = "focus_lost"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apps", nargs="+", choices=APPS, default=list(APPS))
    parser.add_argument("--files", nargs="+", choices=FILES, default=["real", "medium", "large"])
    parser.add_argument("--extended", action="store_true", help="Allow 300 s to open and 60 s for a zoom response")
    parser.add_argument("--trials", type=int, default=3)
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("Use a positive number of trials")
    subprocess.run(["bench/build-meter.sh"], check=True)
    folder = Path(tempfile.mkdtemp(prefix="trials-", dir="build"))
    print(f"Raw results and paired window captures in {folder}", flush=True)
    with (folder / "results.jsonl").open("w") as log:
        for key in args.files:
            path = FILES[key]
            checksum = digest(path).hex()
            stopped = set()
            for i in range(args.trials):
                # Rotate which viewer goes first on the same input.
                k = i % len(args.apps)
                for name in args.apps[k:] + args.apps[:k]:
                    if name in stopped:
                        continue
                    data = trial(name, path, folder / f"{key}-{name}-{i+1}", args.extended)
                    data.update(trial=i + 1, sha256=checksum, extended=args.extended)
                    print(json.dumps(data, separators=(",", ":")), file=log, flush=True)
                    print(f"{key} {name} #{i+1} {data['status']} {data['first_ms']} ms "
                          f"{data['peak_rss']/2**20:.1f} MiB {len(data['changes_ms'])} changes", flush=True)
                    if data["status"] in ("memory_limit", "open_timeout", "zoom_timeout"):
                        stopped.add(name)
                    elif data["status"] == "focus_lost":
                        parser.exit(3, "The benchmark window lost focus. Rerun on a quiet desktop.\n")
                    elif data["status"] != "ok":
                        raise RuntimeError(data)
            if digest(path).hex() != checksum:
                raise RuntimeError(f"Input changed during measurement: {path}")
