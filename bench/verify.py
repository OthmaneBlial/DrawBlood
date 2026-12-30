"""Cross-check the Blood model against an independent XML reader for the benchmark corpus."""
import argparse
import base64
from collections import Counter
from html.parser import HTMLParser
from itertools import pairwise
import json
import math
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote
from xml.etree import ElementTree as ET
import zlib


def pages(path):
    root = ET.parse(path).getroot()
    if root.tag == "mxGraphModel":
        yield root.find("root")
        return
    for diagram in root.findall("diagram"):
        model = diagram.find("mxGraphModel")
        if model is None:
            data = diagram.text.strip()
            if not data.startswith("<"):
                encoded = "".join(data.split())
                data = zlib.decompress(base64.b64decode(encoded + "=" * (-len(encoded) % 4), validate=True), -15).decode()
                if not data.lstrip().startswith("<"):
                    data = unquote(data)
            model = ET.fromstring(data)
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


def close(actual, expected):
    return all(math.isclose(a, b, abs_tol=0.001) for a, b in zip(actual, expected, strict=True))


def check_route(key, cell, terminals, points, origin, counts):
    if len(points) < 2:
        raise AssertionError((key, "empty route"))

    def absolute(point):
        return [origin[i] + float(point.get(k, 0)) for i, k in enumerate(("x", "y"))]

    bends = cell.findall("mxGeometry/Array[@as='points']/mxPoint")
    if bends:
        if not all(close(pt, absolute(bend)) for pt, bend in zip(points[1:-1], bends, strict=True)):
            raise AssertionError((key, "waypoints", points))
        counts["waypoints"] += len(bends)
    for terminal, name, actual in zip(terminals, ("sourcePoint", "targetPoint"), (points[0], points[-1])):
        if terminal is not None:
            continue
        point = cell.find(f"mxGeometry/mxPoint[@as='{name}']")
        if point is None or not close(actual, absolute(point)):
            raise AssertionError((key, name, actual))
        counts["free ends"] += 1
    counts["visible routes"] += 1


def check_grid(record, index):
    """Derive each expected block and the two boundary points of its incoming arrow."""
    row, step = divmod(index, 400)
    column = 399 - step if row % 2 else step
    x, y = 32 + column * 180, 32 + row * 80
    if record[2] == "vertex":
        if record[:2] != [f"v{index}", f"Node {index:06d}"] or not close(record[3:7], [x, y, 132, 44]):
            raise AssertionError(("grid block", index, record))
        return
    if step == 0:  # Down to the next row.
        ends = ([x + 66, y - 36], [x + 66, y])
    elif row % 2:  # Right to left.
        ends = ([x + 180, y + 22], [x + 132, y + 22])
    else:
        ends = ([x - 48, y + 22], [x, y + 22])
    if (len(record) != 8 or record[:5] != [f"e{index}", "", "edge", f"v{index - 1}", f"v{index}"]
            or len(record[7]) != 2 or not all(close(p, q) for p, q in zip(record[7], ends))):
        raise AssertionError(("grid arrow", index, record))


def verify(path, inspector="build/inspect", grid_count=None):
    counts = Counter()
    with subprocess.Popen([inspector, "--cells", path], stdout=subprocess.PIPE) as proc:
        for page in pages(path):
            counts["pages"] += 1
            if json.loads(proc.stdout.readline()) != ["page", counts["pages"]]:
                raise AssertionError(("page boundary", counts["pages"]))
            nodes = {}
            objects = {}
            for obj in page:
                cell = obj if obj.tag == "mxCell" else obj.find("mxCell")
                key = obj.get("id", cell.get("id"))
                nodes[key] = cell, obj.get("label", cell.get("value", ""))
                if obj is not cell:
                    objects[key] = obj.attrib

            def substitute(match):
                owner = key
                while owner in nodes:
                    fields = objects.get(owner, {})
                    if match[1] in fields:
                        counts["substitutions"] += 1
                        return fields[match[1]]
                    owner = nodes[owner][0].get("parent")
                counts["unresolved placeholders"] += 1
                return match[0]

            def visible(cell):
                if cell.get("visible") == "0":
                    return False
                parent = nodes.get(cell.get("parent"))
                if parent and (parent[0].get("collapsed") == "1" or not visible(parent[0])):
                    return False
                if cell.get("edge") == "1":
                    for side in ("source", "target"):
                        terminal = nodes.get(cell.get(side))
                        if terminal:
                            if not visible(terminal[0]):
                                return False
                        elif cell.find(f"mxGeometry/mxPoint[@as='{side}Point']") is None:
                            return False
                return True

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
                if grid_count is not None:
                    check_grid(actual, counts["edges"] + 1 if cell.get("edge") == "1" else counts["vertices"])
                if "html=1" in cell.get("style", "").split(";") and any(c in text for c in "<&"):
                    parser = Label()
                    parser.feed(text)
                    parser.close()
                    text = parser.text
                if objects.get(key, {}).get("placeholders") == "1":
                    text = re.sub(r"%([\w.:-]+)%", substitute, text)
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
                    if actual[2:5] != ["edge", *terminals] or actual[6] != cell.get("parent"):
                        raise AssertionError((key, "connection", actual))
                    if len(actual) != (8 if visible(cell) else 7):
                        raise AssertionError((key, "route visibility", actual))
                    if len(actual) == 8:
                        parent = nodes.get(cell.get("parent"))
                        origin = position(parent[0]) if parent else [0, 0]
                        check_route(key, cell, terminals, actual[7], origin, counts)
                    counts["edges"] += 1
                else:
                    expected = position(cell, actual[8:])
                    if actual[2] != "vertex" or actual[7] != cell.get("parent") or not close(actual[3:7], expected):
                        raise AssertionError((key, "geometry", expected, actual))
                    counts["vertices"] += 1
        if proc.stdout.read(1) or proc.wait() or not counts["pages"]:
            raise AssertionError("Unexpected output, no pages or inspector failure")
    if grid_count is not None:
        if (counts["pages"], counts["vertices"], counts["visible routes"]) != (1, grid_count, grid_count - 1):
            raise AssertionError(("grid size", grid_count, counts))
        counts["checked arrow endpoints"] = 2 * counts["visible routes"]
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--inspector", default="build/inspect")
    parser.add_argument("--grid-count", type=int, help="Also check the generator's geometry and arrow endpoints")
    args = parser.parse_args()
    for path in args.files:
        print(f"{path} matched {dict(verify(path, args.inspector, args.grid_count))}")
