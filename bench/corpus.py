"""Reproduce the external corpus without committing third-party diagrams."""
from collections import Counter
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


if __name__ == "__main__":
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
