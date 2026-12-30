"""Cross-check the Blood model against an independent XML reader for the benchmark corpus."""
import argparse
import base64
from collections import Counter
from html.parser import HTMLParser
from itertools import pairwise
import json
import math
from pathlib import Path
import subprocess
from urllib.parse import unquote
from xml.etree import ElementTree as ET
import zlib


def pages(path):
    for diagram in ET.parse(path).findall("diagram"):
        model = diagram.find("mxGraphModel")
        if model is None:
            raw = zlib.decompress(base64.b64decode(diagram.text), -15)
            model = ET.fromstring(unquote(raw.decode()))
        yield model.find("root")


class Label(HTMLParser):
    text = ""

    def handle_starttag(self, tag, attrs):
        if tag == "br" or (tag in {"div", "p", "li"} and self.text and not self.text.endswith("\n")):
            self.text += "\n"

    def handle_data(self, data):
        self.text += data.replace("\xa0", " ")


def on_path(points, x, y):
    # Check relative label placement on the polyline chosen by the viewer.
    # This makes no claim that an automatic route is identical to draw.io's.
    length = sum(math.dist(a, b) for a, b in pairwise(points))
    distance = min(1, max(0, (x + 1) / 2)) * length
    for a, b in pairwise(points):
        d = math.dist(a, b)
        if d and distance <= d:
            dx, dy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
            return a[0] + distance * dx + y * dy, a[1] + distance * dy - y * dx
        distance -= d
    return points[-1]


def verify(path, inspector="build/inspect"):
    counts = Counter()
    with subprocess.Popen([inspector, "--cells", path], stdout=subprocess.PIPE) as proc:
        for page in pages(path):
            counts["pages"] += 1
            nodes = {}
            for obj in page:
                cell = obj if obj.tag == "mxCell" else obj.find("mxCell")
                nodes[obj.get("id", cell.get("id"))] = cell, obj.get("label", cell.get("value", ""))

            def position(cell, routes=()):
                geom = cell.find("mxGeometry")
                if geom is None:
                    return [0, 0, 0, 0]
                x, y, w, h = [float(geom.get(key, 0)) for key in ("x", "y", "width", "height")]
                if cell.get("parent") in nodes:
                    parent = nodes[cell.get("parent")][0]
                    relative = geom.get("relative") == "1"
                    if relative and parent.get("edge") == "1":
                        x, y = on_path(routes[0], x, y)
                        counts["edge labels"] += 1
                    else:
                        px, py, pw, ph = position(parent)
                        if relative:
                            x, y = x * pw, y * ph
                        x, y = px + x, py + y
                    if relative:
                        offset = geom.find("mxPoint[@as='offset']")
                        if offset is not None:
                            x += float(offset.get("x", 0))
                            y += float(offset.get("y", 0))
                return [x, y, w, h]

            for key, (cell, text) in nodes.items():
                if cell.get("edge") != "1" and cell.get("vertex") != "1":
                    continue
                actual = json.loads(proc.stdout.readline())
                if "html=1" in cell.get("style", "").split(";") and any(c in text for c in "<&"):
                    parser = Label()
                    parser.feed(text)
                    parser.close()
                    text = parser.text
                if actual[:2] != [key, text]:
                    raise AssertionError((key, text, actual[:2]))
                if cell.get("edge") == "1":
                    terminals = [cell.get("source"), cell.get("target")]
                    for i, terminal in enumerate(terminals):
                        if terminal is not None and terminal not in nodes:
                            counts["missing terminals"] += 1
                            if actual[5] is not True:
                                raise AssertionError((key, "unreported missing terminal", terminal))
                            terminals[i] = None
                    if actual[2:5] != ["edge", *terminals]:
                        raise AssertionError((key, "connection", actual))
                    counts["edges"] += 1
                else:
                    expected = position(cell, actual[8:])
                    if actual[2] != "vertex" or actual[7] != cell.get("parent") or not all(
                        math.isclose(a, b, abs_tol=0.001)
                        for a, b in zip(actual[3:7], expected, strict=True)
                    ):
                        raise AssertionError((key, "geometry", expected, actual))
                    counts["vertices"] += 1
        if proc.stdout.read(1) or proc.wait() or not counts["pages"]:
            raise AssertionError("Unexpected output, no pages or inspector failure")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--inspector", default="build/inspect")
    args = parser.parse_args()
    for path in args.files:
        print(f"{path} matched {dict(verify(path, args.inspector))}")
