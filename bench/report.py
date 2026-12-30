"""Summarize meter JSONL, parser observations and renderer sweeps. See bench/README.md."""
from collections import defaultdict
import csv
from itertools import pairwise
import json
from pathlib import Path
from statistics import median
import sys


def windows(path):
    groups = defaultdict(list)
    binaries = {}
    for line in path.read_text().splitlines():
        r = json.loads(line)
        if r["status"] != "ok":
            print(f"{r['file']} {r['app']} #{r['trial']} {r['status']} after {r['elapsed_ms']} ms")
            continue
        stamps = [0, *r["changes_ms"], r["burst_ms"]]
        assert stamps == sorted(stamps) and r["sent"] == 60 and r["burst_ms"] == 3000
        if "front_steps" in r:
            assert r["front_steps"] == r["sent"] and r["probe_front"]
        if "executable_sha256" in r:
            digest = r["executable_sha256"]
            assert len(bytes.fromhex(digest)) == 32
            assert binaries.setdefault(r["app"], digest) == digest, f"Mixed binaries for {r['app']}"
        gap = max(b - a for a, b in pairwise(stamps))
        groups[r["file"], r["app"], r["sha256"]].append((
            r["first_ms"], r["response_ms"], r["peak_rss"] / 2**20,
            r["peak_footprint"] / 2**20, len(r["changes_ms"]), gap))
    print("File | App | N | Visible ms | Usable ms | RSS MiB | Footprint MiB | Changes/3s | Max gap ms")
    for (name, app, _), runs in sorted(groups.items()):
        values = (f"{median(col):.1f}" for col in zip(*runs, strict=True))
        print(" | ".join([name, app, str(len(runs)), *values]))


def parser(path):
    groups = defaultdict(list)
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            groups[row["file"], row["build"]].append((
                int(row["load_us"]) / 1000, int(row["max_rss"]) / 2**20, int(row["peak_footprint"]) / 2**20))
    print("File | Build | N | Load ms | RSS MiB | Footprint MiB")
    for (name, build), runs in sorted(groups.items()):
        values = (f"{median(col):.1f}" for col in zip(*runs, strict=True))
        print(" | ".join([name, build, str(len(runs)), *values]))


def visibility(path):
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    assert [int(r["position"]) for r in rows] == list(range(501))
    print(f"Opening view: {rows[0]['blocks']} blocks, {rows[0]['wires']} wires")
    for key in ("indexed_ns", "scan_ns"):
        samples = sorted(int(r[key]) / 1000 for r in rows[1:])
        assert samples[0] > 0
        print(f"{key}: median {median(samples):.2f} µs, p95 {samples[474]:.2f} µs")


def sweep(path):
    frames = [line.split() for line in path.read_text().splitlines()]
    assert [int(f[0]) for f in frames] == list(range(480))
    ms = sorted(int(f[2]) / 1000 for f in frames)
    assert ms[0] > 0
    return median(ms), ms[455], ms[-1], sum(x > 1000/60 for x in ms)


def zoom(runs):
    typical, p95, slowest, late = zip(*runs, strict=True)
    print(f"Median {median(typical):.3f} ms, p95 {median(p95):.3f} ms, max {max(slowest):.3f} ms, "
          f"{sum(late)} of {480 * len(runs)} above 16.67 ms")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python3 bench/report.py RESULTS.jsonl | parser.tsv | SWEEP.tsv ...")
    profiles = defaultdict(list)
    for path in map(Path, sys.argv[1:]):
        print(path)
        if path.name == "parser.tsv":
            parser(path)
        elif path.name == "visibility.tsv":
            visibility(path)
        elif path.suffix == ".tsv":
            stats = sweep(path)
            zoom([stats])
            name, _, trial = path.stem.rpartition("-")
            if name.startswith("zoom-") and trial.isdigit():
                profiles[path.with_name(name)].append(stats)
        else:
            windows(path)
    for series, runs in sorted(profiles.items()):
        if len(runs) > 1:
            print(f"{series} ({len(runs)} runs)")
            zoom(runs)
