"""Compare peak RSS after one and ten passes through the same mixed document."""
import hashlib
from pathlib import Path
import subprocess


def diagrams(path):
    data = Path(path).read_bytes()
    return data[data.index(b"<diagram"):data.rindex(b"</diagram>") + len(b"</diagram>")]


def digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


if __name__ == "__main__":
    book = Path("build/switch.drawio")
    with book.open("wb") as stream:
        stream.write(b"<mxfile>")
        stream.write(diagrams("examples/Dispatch.drawio"))
        stream.write(diagrams("build/grid.drawio"))
        stream.write(diagrams("build/grid-z.drawio").replace(b'id="grid"', b'id="compressed"', 1))
        stream.write(b'<diagram name="Corrupt">!?bad!</diagram></mxfile>')
    before = digest(book)
    for passes in (1, 10):
        trial = subprocess.run(["/usr/bin/time", "-l", "build/pages", book, str(passes)],
                               text=True, capture_output=True, check=True)
        rss = next(line for line in trial.stderr.splitlines() if "maximum resident set size" in line)
        assert trial.stdout.strip() == f"{passes * 5} page loads and frames"
        assert digest(book) == before
        print(f"{trial.stdout.strip()}, peak RSS {int(rss.split()[0]) / 2**20:.1f} MiB, file unchanged")
