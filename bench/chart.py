"""Generate the README figure from the actual window trials. No plotting dependencies."""
import json
from pathlib import Path
from statistics import median
import sys


def figure(records):
    rows = [r for r in records if r["file"] == "grid.drawio"]
    assert len({r["sha256"] for r in rows}) == 1
    assert sum(r["app"] == "DiaCraft" and r["status"] == "open_timeout" for r in rows) == 2
    apps = ("DrawBlood", "draw.io")
    trials = [[r for r in rows if r["app"] == app and r["status"] == "ok"] for app in apps]
    assert all(len(group) == 3 for group in trials)
    assert all(len({r.get("executable_sha256") for r in group}) == 1 for group in trials)
    assert all(r["sent"] == 60 and r["burst_ms"] == 3000 for group in trials for r in group)

    def medians(field, divisor):
        return [median(r[field] for r in group) / divisor for group in trials]

    first = medians("response_ms", 1000)
    rss = medians("peak_rss", 2**20)
    colors = ("#ff637c", "#b8c5dc")
    out = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="476" viewBox="0 0 1000 476" role="img" aria-labelledby="title desc">
  <title id="title">Opening the 100,000-block draw.io grid</title>
  <desc id="desc">Medians of three completed launches per app. Each tick is one visible change during the zoom test.</desc>
  <rect width="1000" height="476" rx="22" fill="#141620"/>
  <g font-family="-apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif" fill="#fafbff">
    <text x="34" y="46" font-size="25" font-weight="700">100,000 blocks · 99,999 connectors</text>
    <text x="966" y="45" text-anchor="end" font-size="17" fill="#b8c5dc">Apple M2  /  16 GiB  /  Plain XML</text>
    <path d="M34 70H966M500 96V243M34 270H966M34 418H966" stroke="#363b4b"/>''']

    for x, values, big, title, unit in [
        (34, first, f"{first[1] / first[0]:.1f}×", "faster to first zoom", "s"),
        (534, rss, f"{100 * (1 - rss[0] / rss[1]):.1f}%", "lower peak RSS", "MiB"),
    ]:
        out.append(f'''    <g transform="translate({x} 0)">
      <text y="143" font-size="54" font-weight="700" fill="#ff8094">{big}</text>
      <text x="182" y="139" font-size="22" font-weight="500">{title}</text>''')
        for i, value in enumerate(values):
            y = 188 + 43 * i
            width = 196 * value / max(values)
            number = f"{value:.3f}" if unit == "s" else f"{value:,.1f}"
            name = "DrawBlood" if i == 0 else "draw.io"
            out.append(f'''      <text y="{y}" font-size="18" font-weight="600">{name}</text>
      <rect x="108" y="{y-13}" width="196" height="13" rx="3" fill="#303445"/>
      <rect x="108" y="{y-13}" width="{width:.2f}" height="13" rx="1.5" fill="{colors[i]}"/>
      <text x="432" y="{y}" text-anchor="end" font-size="18">{number} {unit}</text>''')
        out.append('    </g>')

    out.append('''    <text x="34" y="306" font-size="21" font-weight="600">60 zoom commands in 3 seconds</text>
    <text x="966" y="305" text-anchor="end" font-size="16" fill="#b8c5dc">Each tick marks a visible update · Three trials</text>''')
    for i, group in enumerate(trials):
        y = 348 + i * 44
        updates = median(len(r["changes_ms"]) for r in group)
        out.append(f'''    <text x="34" y="{y}" font-size="18" font-weight="600">{apps[i]}</text>
    <text x="966" y="{y}" text-anchor="end" font-size="18">{updates} updates</text>''')
        for j, r in enumerate(group):
            top = y - 18 + j * 9
            out.append(f'    <path d="M149 {top+3}H829" stroke="#3b4051"/>')
            ticks = "".join(f"M{149 + 680 * t / 3000:.1f} {top}v6" for t in r["changes_ms"])
            if ticks:
                out.append(f'    <path d="{ticks}" stroke="{colors[i]}" stroke-width="2.5"/>')
    out.append('''    <text x="34" y="452" font-size="17" fill="#c5cee0">DiaCraft reported insufficient memory on both attempts to open this file.</text>
  </g>
</svg>''')
    return "\n".join(out)


if __name__ == "__main__":
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("results") / "windows.jsonl"
    print(figure([json.loads(line) for line in data.read_text().splitlines()]))
