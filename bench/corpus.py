"""Reproduce the external corpus without committing third-party diagrams."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import subprocess
import tarfile
from urllib.request import urlopen

from verify import verify

REVISION = "844e04e13de45dec8e5c57b503b66ef859517bca"


def fetch():
    files = []
    url = f"https://codeload.github.com/jgraph/drawio-diagrams/tar.gz/{REVISION}"
    with urlopen(url, timeout=60) as stream, tarfile.open(fileobj=stream, mode="r|gz") as archive:
        for entry in archive:
            if not entry.isfile() or not entry.name.endswith(".drawio"):
                continue
            path = Path("build/real", *Path(entry.name).parts[1:])
            if not path.resolve().is_relative_to(Path("build/real").resolve()):
                raise ValueError(entry.name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.extractfile(entry).read())
            files.append(path)
    if len(files) != 158:
        raise ValueError(f"Expected 158 files, got {len(files)}")
    return files


def render(rows):
    folder = Path("build/corpus-frames")
    folder.mkdir(exist_ok=True)
    with Path("build/corpus.csv").open("w", newline="") as stream:
        log = csv.writer(stream, lineterminator="\n")
        log.writerow(["frame", "source", "page", "visible_blocks", "visible_connectors", "rendering_notes"])
        for index, row in enumerate(rows):
            path, page, blocks, wires, notes, _ = row.split("\t")
            output = folder / f"{index:03}.png"
            subprocess.run(["build/render", path, output.resolve(), str(int(page) - 1), "1180", "760"],
                           timeout=30, check=True)
            with output.open("rb") as png:
                if png.read(8) != b"\x89PNG\r\n\x1a\n":
                    raise ValueError(f"No rendered image for {path}, page {page}")
            log.writerow([output.name, Path(path).relative_to("build/real"), page, blocks, wires, notes])
    print(f"Rendered {len(rows)} pages in {folder}, counts in build/corpus.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="Render every page in a fresh Metal process")
    args = parser.parse_args()
    files = fetch()
    result = subprocess.check_output(["build/inspect", *files])
    Path("build/all.tsv").write_bytes(result)
    if len(result.splitlines()) != 344:
        raise AssertionError("Expected 344 pages")
    print("Parsed 344 pages from 158 files. Per-page counts and µs in build/all.tsv")
    total = Counter()
    for path in files:
        try:
            total.update(verify(path))
        except Exception as error:
            raise AssertionError(f"Mismatch in {path}") from error
    print(f"Matched {dict(total)}")
    if args.render:
        render(result.decode().splitlines())
