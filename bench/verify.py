"""Cross-check the Blood model against an independent XML reader for the benchmark corpus."""
import argparse
import base64
import html
import json
import math
from pathlib import Path
import re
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


def verify(path, inspector):
    blocks = edges = 0
    with subprocess.Popen([inspector, "--cells", path], stdout=subprocess.PIPE) as proc:
        for page in pages(path):
            nodes = {}
            for obj in page:
                cell = obj if obj.tag == "mxCell" else obj.find("mxCell")
                nodes[obj.get("id", cell.get("id"))] = cell, obj.get("label", cell.get("value", ""))

            def position(cell):
                geom = cell.find("mxGeometry")
                if geom is None:
                    return [0, 0, 0, 0]
                x, y, w, h = [float(geom.get(key, 0)) for key in ("x", "y", "width", "height")]
                if cell.get("parent") in nodes:
                    parent = nodes[cell.get("parent")][0]
                    px, py, pw, ph = position(parent)
                    if geom.get("relative") == "1":
                        if parent.get("edge") == "1":
                            raise ValueError("Reference reader does not lay out labels along edges")
                        x, y = x * pw, y * ph
                        offset = geom.find("mxPoint[@as='offset']")
                        if offset is not None:
                            x += float(offset.get("x", 0))
                            y += float(offset.get("y", 0))
                    x, y = px + x, py + y
                return [x, y, w, h]

            for key, (cell, text) in nodes.items():
                if cell.get("edge") != "1" and cell.get("vertex") != "1":
                    continue
                actual = json.loads(proc.stdout.readline())
                if "html=1" in cell.get("style", ""):
                    text = re.sub(r"<br\b[^>]*>", "\n", text, flags=re.I)
                    text = html.unescape(re.sub(r"<[^>]*>", "", text)).replace("\xa0", " ")
                if actual[:2] != [key, text]:
                    raise AssertionError((key, text, actual[:2]))
                if cell.get("edge") == "1":
                    if actual[2:] != ["edge", cell.get("source"), cell.get("target")]:
                        raise AssertionError((key, "connection", actual))
                    edges += 1
                else:
                    expected = position(cell)
                    if actual[2] != "vertex" or not all(
                        math.isclose(a, b, abs_tol=0.001)
                        for a, b in zip(actual[3:], expected, strict=True)
                    ):
                        raise AssertionError((key, "geometry", expected, actual))
                    blocks += 1
        if proc.stdout.read(1) or proc.wait() or not blocks:
            raise AssertionError("Unexpected output, empty graph or inspector failure")
    print(f"{path}: {blocks:,} vertices and {edges:,} edges match")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--inspector", default="build/inspect")
    args = parser.parse_args()
    for path in args.files:
        verify(path, args.inspector)
