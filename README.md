<p align="center">
  <img src="mac/DrawBlood.svg" width="92" height="92" alt="">
</p>
<h1 align="center">DrawBlood</h1>
<p align="center">
  <strong>Explore large draw.io diagrams on Apple Silicon.</strong><br>
  A read-only macOS viewer built with <a href="https://github.com/anomalyco/blood">Blood</a>, <code>pkg/ui</code> and Metal.
</p>
<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#file-support">File support</a> ·
  <a href="docs/Engine.md">Inside the engine</a>
</p>

![DrawBlood on macOS showing Dispatch, the three-page diagram bundled with the app](docs/DrawBlood.png)

Open a diagram, search for a label and follow its connections. DrawBlood loads
one page at a time, draws the visible region and remembers where you were on
each page. It never writes to the original file.

## Quick start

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

The build produces a locally signed, unnotarized app. Launch it without a file
to explore [Dispatch](examples/Dispatch.drawio). Press **⌘F** and type
`restock`. Press Escape, switch to **Warehouse**, then return to **Order routing**
to pick up where you left off. Use **⌘O** to open your own file.

| To | Use |
|---|---|
| Pan | Drag, scroll with two fingers or use the arrow keys |
| Zoom | Pinch, scroll a mouse wheel, double-click or press ⌘+ / ⌘− |
| Fit the page / return to 100% | ⌘0 / ⌘1 |
| Move between pages | Sidebar, Page Up / Page Down or ⌘[ / ⌘] |
| Find on this page | ⌘F, then Return / ⇧Return to step through matches |
| Hide or show the sidebar | ⌃⌘S |

## Benchmarks

A [draw.io Desktop user](https://github.com/jgraph/drawio-desktop/issues/1758)
reported that a 20 MB family tree used 2.6 GB of RAM on opening and 6–7 GB
after edits on Windows. That report motivated DrawBlood. We measured opening
and navigation on an Apple M2 Mac with 16 GiB of memory.

In a [page-switching run](bench/pages.py), a fresh DrawBlood process peaked
at **89.4 MiB** of resident memory for 5 loads and **89.3 MiB** for 50 loads.
Each pass opened two 100,000-block pages, recovered from a corrupt page and
returned to a small diagram. The renderer ran offscreen with search active.

### Try 100,000 connected blocks

Generate a 400 × 250 grid with 99,999 connectors using Python 3.10+.

```sh
python3 bench/generate.py build/grid.drawio
python3 bench/generate.py build/grid-z.drawio --compressed
open -a "$PWD/build/DrawBlood.app" "$PWD/build/grid.drawio"
```

Press **⌘0** for the whole grid. Double-click a region to read its labels or
search for **Node 099999** to jump to the last block.

[Reproduce the benchmarks](bench/README.md) · [Profiling notes](bench/PROFILE.md)

## File support

- **Documents** — Local UTF-8 `.drawio` and diagram `.xml` files, including
  compressed pages, inline or escaped XML, CDATA and standalone `mxGraphModel`.
- **Shapes** — Boxes, ellipses, diamonds, triangles, hexagons, lines, nested
  groups and text. Connectors support ports, waypoints, detached endpoints,
  dashes and common arrowheads.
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
waypoints and 1,512 detached ends. One real connector referenced a missing
source. DrawBlood flagged it. Automatic routing and styling can still differ
visually from draw.io.
