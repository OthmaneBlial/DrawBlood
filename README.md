<p align="center">
  <img src="mac/DrawBlood.svg" width="82" height="82" alt="">
</p>
<h1 align="center">DrawBlood</h1>
<p align="center">
  <strong>100,000 blocks. A usable view in 596 ms.</strong><br>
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

[![Time to a visible zoom on 100,000 blocks. DrawBlood 596 ms, draw.io Desktop 46,474 ms. Peak RSS 146.0 vs 4,735 MiB. DiaCraft reported insufficient memory.](docs/Benchmark.svg)](bench/RESULTS.md)

From a fresh launch to a visible response to the first zoom, DrawBlood took
**0.596 s** and draw.io Desktop took **46.474 s**. Peak resident memory
was **146.0 MiB** and **4,735 MiB**, respectively. Both opened the same
[34.2 MB XML diagram](bench/generate.py) on the same Mac.

We measured [DrawBlood `4138880`](https://github.com/OthmaneBlial/DrawBlood/commit/4138880bbc1fa8e19bbcbb72c9e99c23eac7ca59)
and draw.io Desktop 33.0.9 in 1180 × 760 pt windows. Each value is the
median of three completed trials. Another draw.io run timed out at 90
seconds. DrawBlood opens a readable section at 100%. The editor starts
at 1%. Each tick represents a visible change during the zoom test.

[Trial records](bench/results/windows.jsonl) · [Full results and caveats](bench/RESULTS.md) · [Measurement method](bench/README.md#window-measurements)

## Why Blood?

We wanted control over which data survives a page change and how much
work a zoom step triggers. Blood lets the parser hand compact arrays of
cells and points directly to the renderer. The same codebase draws the
window through `pkg/ui` and Metal, without a separate UI widget for each cell.

**Ten times the file, 1.4 MiB more memory.** We put ten 100,000-block
pages in one file. Opening the last page of that 342 MB file peaked at
**115.2 MiB** in the offscreen renderer. A single 34 MB page took **113.8 MiB**.
[The reader](src/document.blood) indexes page offsets, streams the requested
page in 64 KiB chunks and releases the previous graph. [See the test](bench/RESULTS.md#one-page-out-of-ten).

**Draw 84 of 199,999 elements.** At 100% zoom, the opening view needs
40 blocks and 44 connectors. The [spatial index](src/viewport.blood) picks
them out before the renderer touches a label. At 500 more positions it
returned the same ordered IDs as a full scan. Finding them took **5.96 µs**
with tiles versus **476.60 µs** by scanning, at the median. Both paths
run in Blood. [Run the experiment](docs/Engine.md#what-the-index-saves).

**Keep zoom work small.** At page scale, [the renderer](src/paint.blood)
uses a tile overview. As you zoom in it brings back individual wires and
readable labels. One thumbnail serves the navigator. The zoom trace above
exposed a regression. The first update came quickly, then the viewer went
quiet for over two seconds. Profiling traced the stall to repeated macOS
menu commands. [This fix](https://github.com/OthmaneBlial/DrawBlood/commit/6ed2de8669fd4ff24b549596b30d81a8d5260bd3)
routes zoom keys directly to the viewer. [Profiling notes](bench/PROFILE.md).

These measurements compare applications with different goals. The
[controlled test](bench/visibility.blood) shows how much the index saves
when both implementations use the same language.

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
