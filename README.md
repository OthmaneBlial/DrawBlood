<p align="center">
  <img src="mac/DrawBlood.svg" width="82" height="82" alt="">
</p>
<h1 align="center">DrawBlood</h1>
<p align="center">
  <strong>100,000 blocks. First zoom in 883 ms.</strong><br>
  A read-only draw.io viewer for Apple Silicon, written in <a href="https://github.com/anomalyco/blood">Blood</a>.
</p>
<p align="center">
  <a href="#quick-start">Try it</a> ·
  <a href="#why-blood">Why Blood?</a> ·
  <a href="bench/RESULTS.md">Full results</a> ·
  <a href="bench/README.md">Reproduce</a> ·
  <a href="#file-support">File support</a>
</p>

## Benchmarks

[![Time to a visible zoom on 100,000 blocks. DrawBlood 883 ms, draw.io Desktop 46,474 ms. Peak RSS 141.3 vs 4,735 MiB. DiaCraft reported insufficient memory.](docs/Benchmark.svg)](bench/RESULTS.md)

We launched each app with the same [34.2 MB diagram](bench/generate.py)
and pressed **⌘+** as soon as the diagram appeared. DrawBlood showed the
first blocks in **722 ms**. At **883 ms** the zoom was visible. In draw.io
Desktop the first zoom appeared at **46.474 s**.

These are medians of three completed runs of [DrawBlood `02b4543`](https://github.com/OthmaneBlial/DrawBlood/commit/02b45432141267b446598f241c4ed5430636bbe6)
and draw.io Desktop 33.0.9 on one Mac. Another draw.io run timed out at
90 seconds. Both windows measured 1180 × 760 pt. DrawBlood starts with a
readable section at 100%. The editor starts at 1%.

Each row of pink ticks is a separate three-second run. DrawBlood showed
**60 visible changes in each run**. [Profiling a two-second pause](bench/RESULTS.md#where-the-two-second-pause-came-from)
led us to handle zoom keys directly in Blood.

[Timed frames](bench/RESULTS.md#the-frames-we-timed) · [Same-session repeat](bench/RESULTS.md#same-session-cross-check) · [Raw trials](bench/results/windows.jsonl) · [Reproduce](bench/README.md#window-measurements)

### 10,000 blocks across three apps

All three viewers opened the smaller grid in each of three trials.

| Viewer | First visible zoom | Peak resident memory | Visible changes in 3 s |
|---|---:|---:|---:|
| **DrawBlood** | **1.502 s** | **105.5 MiB** | **60** |
| DiaCraft | 7.149 s | 777.6 MiB | 59 |
| draw.io Desktop | 11.567 s | 1,759.0 MiB | 0 |

These trials ran in a busier session. We repeated the test with just
DrawBlood, alternating the two files. In that [paired run](bench/RESULTS.md#ten-times-the-blocks),
the first zoom took **461 ms** on 10k and **602 ms** on 100k. See also
[the public draw.io example](bench/RESULTS.md#where-all-three-opened-the-file).

## Why Blood?

**The 100k diagram has 199,999 drawable elements. The opening view needs 84.**

We built DrawBlood around that difference. The [Blood reader](src/document.blood)
streams one page into arrays of cells and points. Search can reach every
label on the page. A [tile index](src/viewport.blood) picks out just the
40 blocks and 44 connectors in view. Blood’s `pkg/ui` sends the drawing
to Metal. Each block is a record in an array, so it needs no UI widget.

We measured the cost of those choices inside DrawBlood. Both versions of
the reader and both selection algorithms use Blood 0.0.27.

| Experiment | What we measured |
|---|---|
| [Stream the compressed page](bench/PROFILE.md#what-changed-in-the-reader) | Peak reader memory fell from **167.3 to 47.5 MiB**. Decoding and building the graph took 197.3 ms, up 1.9 ms. |
| [Select the visible cells](docs/Engine.md#what-the-index-saves) | The index took **5.50 µs** at the median. Scanning every cell took **463.19 µs**. Both returned the same IDs in the same order at 500 positions. |
| [Open page 10 of a 342 MB file](bench/RESULTS.md#one-page-out-of-ten) | A single page peaked at **112.1 MiB**. Opening the last of ten pages peaked at **112.6 MiB** in the same offscreen renderer. |

When you zoom out, [the renderer](src/paint.blood) switches to a tile
overview. Zoom back in and the wires and labels return. Changing pages
keeps your position and zoom level and frees the previous graph.

## Quick start

![DrawBlood on macOS showing Dispatch, the three-page diagram bundled with the app](docs/DrawBlood.png)

Open a diagram, search for a label and follow its connections. DrawBlood loads
one page at a time, draws the visible region and remembers where you were on
each page. It never writes to the original file.

On an Apple Silicon Mac with macOS 15+, Xcode Command Line Tools and
[Blood 0.0.27](https://github.com/anomalyco/blood/releases/tag/v0.0.27), run

```sh
git clone https://github.com/OthmaneBlial/DrawBlood.git
cd DrawBlood
blood pkg fetch
./build.sh
open build/DrawBlood.app
```

<details>
<summary>Run the pinned compiler from a temporary directory</summary>

```sh
tools=$(mktemp -d)
(
  set -e
  cd "$tools"
  curl -fsSL --retry 3 https://github.com/anomalyco/blood/releases/download/v0.0.27/blood-0.0.27-macos-arm64.tar.gz -o compiler.tgz
  echo 'cc95dee3f8a31e936fe7514a99278d6b0498cbb72079a117b37cb08515e1ce2a  compiler.tgz' | shasum -a 256 -c -
  tar -xzf compiler.tgz
) && export PATH="$tools:$PATH"
```

</details>

The app is locally signed and unnotarized. Launch it without a file
to explore [Dispatch](examples/Dispatch.drawio). Press **⌘F** and type
`restock`. Press Escape, switch to **Warehouse**, then return to **Order routing**
to pick up where you left off. Use **⌘O** to open your own file.

[Try the 100,000-block file](bench/README.md#input-and-model-checks) and
search for **Node 099999** to jump to the last block.

| To | Use |
|---|---|
| Pan | Drag, scroll with two fingers or use the arrow keys |
| Zoom | Pinch, scroll a mouse wheel, double-click or press ⌘+ / ⌘− |
| Fit the page / return to 100% | ⌘0 / ⌘1 |
| Move between pages | Sidebar, Page Up / Page Down or ⌘[ / ⌘] |
| Find on this page | ⌘F, then Return / ⇧Return to step through matches |
| Hide or show the sidebar | ⌃⌘S |

## File support

- **Documents** — Local UTF-8 `.drawio` and diagram `.xml` files, including
  compressed pages, inline or escaped XML, CDATA and standalone `mxGraphModel`.
- **Shapes** — Boxes, ellipses, diamonds, triangles, hexagons, lines, nested
  groups and text. Local and inherited label fields are searchable. Connectors
  support ports, waypoints, detached endpoints, dashes and common arrowheads.
- **Rendering notes** — Click the amber count to locate simplified elements.
  Custom stencils and images can become placeholders. Rich labels become plain
  text. Fonts, automatic routes, tables and swimlanes may differ from draw.io.
  Missing endpoints are listed when a connector cannot be drawn.

Dense overviews hide individual wires. Zoom in to restore detail. Search uses
the full text even when a label is too small or long to display. The app does
not edit diagrams, fetch remote images or import embedded PNG or PDF diagrams.

### What we checked

An independent XML reader compared the Blood model with both 100,000-block
files and [158 public diagrams](bench/README.md#input-and-model-checks) across
344 pages. It checked text, IDs, positions and connections, including 2,139
waypoints, 1,512 detached ends and 327 label substitutions. DrawBlood flagged
the one connector that referenced a missing source. On each large grid
we also checked that all 199,998 arrow endpoints met the correct block edges.

All 344 pages rendered to PNG. [See the counts and rendering notes by
page](bench/results/corpus.csv). The model checks cover diagram data.
Automatic routing and styling can still differ visually from draw.io.
