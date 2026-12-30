"""Write a deterministic connected, serpentine draw.io grid. Python 3.10+."""
import argparse
import base64
from pathlib import Path
from urllib.parse import quote
import zlib


def cells(count):
    yield '<mxGraphModel grid="1" page="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
    for i in range(count):
        row, col = divmod(i, 400)
        x = (399 - col if row % 2 else col) * 180 + 32
        y = row * 80 + 32
        fill, stroke = (("dae8fc", "6c8ebf"), ("d5e8d4", "82b366"),
                        ("fff2cc", "d6b656"), ("e1d5e7", "9673a6"))[(row + col // 5) % 4]
        yield (f'<mxCell id="v{i}" value="Node {i:06d}" vertex="1" parent="1" '
               f'style="rounded=1;whiteSpace=wrap;html=1;fillColor=#{fill};strokeColor=#{stroke};">'
               f'<mxGeometry x="{x}" y="{y}" width="132" height="44" as="geometry"/></mxCell>')
        if i:
            yield (f'<mxCell id="e{i}" edge="1" parent="1" source="v{i-1}" target="v{i}">'
                   '<mxGeometry relative="1" as="geometry"/></mxCell>')
    yield '</root></mxGraphModel>'


def write(path, count, compressed):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as out:
        out.write(f'<mxfile><diagram id="grid" name="{count:,} connected blocks">')
        if compressed:
            compressor = zlib.compressobj(6, wbits=-15)
            pieces = (compressor.compress(quote(s, safe="").encode()) for s in cells(count))
            data = b"".join(pieces) + compressor.flush()
            out.write(base64.b64encode(data).decode())
        else:
            out.writelines(cells(count))
        out.write("</diagram></mxfile>\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--count", type=int, default=100_000)
    parser.add_argument("--compressed", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.count < 500_000:
        parser.error("use 1 to 499999 blocks")
    write(args.output, args.count, args.compressed)
