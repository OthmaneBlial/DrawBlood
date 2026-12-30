"""Measure active-page loading, switching, and opening one page in a larger book."""
import argparse
import hashlib
from pathlib import Path
import subprocess


def diagrams(path):
    data = Path(path).read_bytes()
    return data[data.index(b"<diagram"):data.rindex(b"</diagram>") + len(b"</diagram>")]


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.digest()


def measure(*command):
    trial = subprocess.run(["/usr/bin/time", "-l", *command], text=True, capture_output=True, check=True)
    def stat(key):
        return next(int(line.split()[0]) for line in trial.stderr.splitlines() if key in line)
    return trial.stdout.strip(), stat("maximum resident set size"), stat("peak memory footprint")


def reader():
    builds = [("before", "build/inspect-baseline"), ("final", "build/inspect")]
    print("build\tfile\tload_us\tmax_rss\tpeak_footprint")
    for name in ("grid.drawio", "grid-z.drawio"):
        path = Path("build") / name
        before = digest(path)
        for _ in range(7):
            for label, exe in builds:
                report, rss, footprint = measure(exe, path)
                file, page, blocks, wires, notes, us = report.split("\t")
                assert file == str(path) and (page, blocks, wires, notes) == ("1", "100000", "99999", "0")
                assert min(int(us), rss, footprint) > 0
                print(label, name, us, rss, footprint, sep="\t")
            builds.reverse()
        assert before == digest(path)


def catalog():
    single = Path("build/grid.drawio")
    book = Path("build/grid-book.drawio")
    page = diagrams(single)
    assert page.count(b"<diagram ") == 1 and page.count(b' vertex="1"') == 100_000
    with book.open("wb") as stream:
        stream.write(b"<mxfile>")
        for i in range(1, 11):
            stream.write(page.replace(b'id="grid"', f'id="grid-{i}"'.encode(), 1)
                         .replace(b'100,000 connected blocks', f'Grid {i} of 10'.encode(), 1)
                         .replace(b'Node 000000', f'Page {i} start'.encode(), 1))
        stream.write(b"</mxfile>\n")
    del page
    hashes = [digest(single), digest(book)]
    cases = [(single, 1, 1), (book, 10, 1), (book, 10, 10)]
    print("trial,file_bytes,pages,opened_page,peak_rss_bytes")
    for run in range(3):
        for path, count, number in cases[run:] + cases[:run]:
            output = Path(f"build/pages-{count}-open-{number}-{run + 1}.png").resolve()
            _, rss, _ = measure("build/render", path, output, str(number - 1), "1180", "760")
            assert output.read_bytes().startswith(b"\x89PNG") and rss > 0
            print(f"{run + 1},{path.stat().st_size},{count},{number},{rss}")
    assert hashes == [digest(single), digest(book)]


def switching():
    book = Path("build/switch.drawio")
    with book.open("wb") as stream:
        stream.write(b"<mxfile>")
        stream.write(diagrams("examples/Dispatch.drawio"))
        stream.write(diagrams("build/grid.drawio"))
        stream.write(diagrams("build/grid-z.drawio").replace(b'id="grid"', b'id="compressed"', 1))
        stream.write(b'<diagram name="Corrupt">!?bad!</diagram></mxfile>')
    before = digest(book)
    for passes in (1, 10):
        message, rss, _ = measure("build/pages", book, str(passes))
        assert message == f"{passes * 5} page loads and frames"
        assert digest(book) == before
        print(f"{message}, peak RSS {rss / 2**20:.1f} MiB, file unchanged")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--catalog", action="store_const", dest="run", const=catalog,
                       help="Create and sample a 342 MB, ten-page book")
    modes.add_argument("--reader", action="store_const", dest="run", const=reader,
                       help="Alternate the baseline and current inspectors on the 100k files")
    parser.set_defaults(run=switching)
    parser.parse_args().run()
