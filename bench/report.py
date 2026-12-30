"""Summarize meter JSONL or renderer sweep TSV. See bench/README.md."""
from collections import defaultdict
from itertools import pairwise
import json
from pathlib import Path
from statistics import median
import sys


def windows(path):
    groups = defaultdict(list)
    for line in path.read_text().splitlines():
        r = json.loads(line)
        if r["status"] != "ok":
            print(f"{r['file']} {r['app']} #{r['trial']} {r['status']} after {r['elapsed_ms']} ms")
            continue
        stamps = [0, *r["changes_ms"], r["burst_ms"]]
        assert stamps == sorted(stamps) and r["sent"] == 60 and r["burst_ms"] == 3000
        gap = max(b - a for a, b in pairwise(stamps))
        groups[r["file"], r["app"], r["sha256"]].append((
            r["first_ms"], r["response_ms"], r["peak_rss"] / 2**20,
            r["peak_footprint"] / 2**20, len(r["changes_ms"]), gap))
    print("File | App | N | Visible ms | Usable ms | RSS MiB | Footprint MiB | Changes/3s | Max gap ms")
    for (name, app, _), runs in sorted(groups.items()):
        values = (f"{median(col):.1f}" for col in zip(*runs, strict=True))
        print(" | ".join([name, app, str(len(runs)), *values]))


def sweep(path):
    frames = [line.split() for line in path.read_text().splitlines()]
    assert [int(f[0]) for f in frames] == list(range(480))
    ms = sorted(int(f[2]) / 1000 for f in frames)
    assert ms[0] > 0
    print(f"Median {median(ms):.3f} ms, p95 {ms[455]:.3f} ms, max {ms[-1]:.3f} ms, "
          f"{sum(x > 1000/60 for x in ms)} of 480 above 16.67 ms")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python3 bench/report.py RESULTS.jsonl | SWEEP.tsv ...")
    for path in map(Path, sys.argv[1:]):
        print(path)
        if path.suffix == ".tsv":
            sweep(path)
        else:
            windows(path)
