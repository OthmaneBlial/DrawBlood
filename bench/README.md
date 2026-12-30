# Reproduce the checks

Run from the repository root on Apple Silicon with Python 3.10+, Xcode Command
Line Tools and the pinned Blood toolchain. Generated inputs and results go in `build/`.
External applications and the Electron profile live under
`~/Library/Caches/DrawBlood/bench` so symlinks stay outside the Blood package.

## Input and model checks

```sh
./build.sh
blood build --frozen --release drawblood.inspect.main -o build/inspect
python3 bench/generate.py build/grid-10k.drawio --count 10000
python3 bench/generate.py build/grid.drawio
python3 bench/generate.py build/grid-z.drawio --compressed
python3 bench/verify.py --grid-count 100000 build/grid.drawio build/grid-z.drawio
python3 bench/verify.py --grid-count 10000 build/grid-10k.drawio
python3 bench/verify.py examples/Dispatch.drawio
python3 bench/corpus.py
```

The large grid has 400 columns and 250 rows. It connects consecutive nodes
along a single serpentine path. Each block has a distinct label. The plain
file is 34,184,279 bytes, SHA-256
`28d9f46b32bd4b636521ae0a826479c4034616546f9361edd4d30ccdb1ab089b`.
Compressed byte counts can vary with zlib.

The `--grid-count` check also derives the expected geometry directly from
the grid specification. It checks every block ID, name and rectangle,
then verifies that each arrow actually starts and ends on the facing
boundaries of consecutive blocks. This includes all 249 turns between
rows and all 199,998 endpoints in each large file.

To navigate the grid yourself, run

```sh
open -a "$PWD/build/DrawBlood.app" "$PWD/build/grid.drawio"
```

Press ⌘0 to see the entire grid. Double-click to read a region, or use
⌘F to find `Node 099999` and follow the last incoming arrow.

The verifier uses Python's XML reader and raw DEFLATE decoder independently
of Blood. It compares page boundaries, IDs, plain label text, parent IDs,
absolute block rectangles (within 0.001 diagram units) and connector
terminal IDs. It checks for missing or extra records and derives which
routes should be visible from layers, collapsed groups and endpoints.
For visible routes it compares stored waypoints and detached ends in
their parent’s coordinate system. For labels attached to an edge, it
recalculates the position along the polyline exported by DrawBlood. This
does not check whether draw.io's automatic router chose the same path or
whether pixels match.

The corpus script fetches 158 real files from a
[pinned draw.io examples revision](https://github.com/jgraph/drawio-diagrams/tree/844e04e13de45dec8e5c57b503b66ef859517bca),
records counts for all 344 pages in `build/all.tsv` and checks all 13,103
vertices and 5,107 edges, including hidden elements. The 499 edge labels
are included in the vertex count. One source ID in `er-diagram-library.drawio`
has no corresponding cell. The verifier requires DrawBlood to flag the
connector and leave that terminal unresolved. No third-party diagrams are
redistributed. To render a window offscreen, use the same Metal scene as
the app (zero-based page number, width and height in points).

```sh
blood build --frozen --release drawblood.render.main -o build/render
build/render build/real/blog/automated-layouts.drawio "$PWD/build/layout.png" 0 1180 760
```

To render all 344 pages after the model checks, use the following commands
instead of the plain `corpus.py` invocation. Allow about 100 MiB for PNGs.

```sh
python3 bench/corpus.py --render
cmp build/corpus.csv bench/results/corpus.csv
```

The [per-page log](results/corpus.csv) maps the frame names in
`build/corpus-frames/` to their source files and one-based page numbers.
It counts visible blocks, visible connectors and cells with rendering
notes. A note can indicate a substituted font, simplified markup, a
missing reference or a placeholder. The command checks for a successful
image export. It does not compare the image to a draw.io screenshot.

## On-demand loading

After generating the plain grid and building `build/render`, run

```sh
python3 bench/pages.py --catalog > build/catalog.csv
```

This writes `build/grid-book.drawio` (342 MB) and nine PNGs in `build/`.
Each trial rotates the order of the single-page document and pages 1 and
10 of the larger book. Check the sidebar and the first label in the PNGs.
The benchmark uses a fresh offscreen renderer and macOS `/usr/bin/time -l`
for each row. Group by page count and page number, then divide the median
peak RSS by 1,048,576 to get MiB. [Results](RESULTS.md#one-page-out-of-ten).

## Page switching

After generating both grids, run the following to create a six-page document
in `build/switch.drawio`. The last page is deliberately corrupt.

```sh
blood build --frozen --release drawblood.pages.main -o build/pages
for run in 1 2 3; do python3 bench/pages.py; done
shasum -a 256 build/switch.drawio > build/book.sha256
/usr/bin/time -l build/pages build/switch.drawio 100
shasum -c build/book.sha256
```

Each pass visits Dispatch page 1, the plain grid, the compressed grid, the
broken page and Dispatch page 3. It keeps a search for `Node 099999` active,
checks the selected cell and thumbnail, and presents every page offscreen.
The broken page must clear the old graph, index, search results and thumbnail.
The next valid page must open. The script compares a fresh process doing five
loads to a fresh process doing fifty, measuring peak RSS with macOS
`/usr/bin/time -l`. It also checks the document hash after each run.
The last commands repeat the cycle 100 times in one fresh process.
[See the peaks for 5, 50 and 500 page loads](RESULTS.md#does-memory-grow-as-you-change-pages).

## DrawBlood zoom profile

[Measured results and memory profiling steps](PROFILE.md)

The same renderer can run two continuous zoom cycles across the center of the
100k grid. Each cycle takes 120 logarithmic steps from Fit to 100% and 120
back. The tab-separated columns are frame number, scale and microseconds
from invalidation through offscreen Metal completion. This includes the
sidebar, text and scene layout. It excludes loading, the first warm-up frame,
input delivery and display synchronization. It cannot measure display FPS.

```sh
build/render build/grid.drawio --sweep > build/sweep.tsv
python3 bench/report.py build/sweep.tsv
```

For comparison with the first app build, put the same measurement loop in
an isolated copy of that revision. Omit the two hooks that were added later
for the native inflater and cached thumbnail.

```sh
older=$(mktemp -d)
git archive 88ca66a | tar -xf - -C "$older"
sed -e 's/, drawblood.Deflate//' -e '/s.preview_page(mut sh)/d' bench/render.blood > "$older/bench/render.blood"
here="$PWD"
(cd "$older" && blood pkg fetch && blood build --frozen --release drawblood.render.main -o "$here/build/render-baseline")
build/render-baseline build/grid.drawio --sweep > build/baseline.tsv
python3 bench/report.py build/baseline.tsv
```

## Window measurements

[Measurements and incomplete trials](RESULTS.md)

Close the test applications first. The meter opens real windows and briefly
activates them. Use a light desktop appearance, a display large enough for an
1180 × 760 pt window and a quiet Mac. macOS must allow Screen Recording and
Accessibility for the terminal running the meter. DrawBlood itself needs neither.
For DrawBlood alone, run the following after generating the inputs.

```sh
python3 bench/measure.py --apps drawblood --files real medium large compressed
```

For the comparison, use the arm64 builds of
[draw.io Desktop 33.0.9](https://github.com/jgraph/drawio-desktop/releases/tag/v33.0.9)
and [DiaCraft 0.3.0](https://github.com/intergrado/diacraft/releases/tag/v0.3.0).
The commands below use the GitHub CLI. Check the publishers' installation
instructions and launch each app once before recording. The runner uses a
separate draw.io profile. DiaCraft may record these fixtures in its recent files.

```sh
mkdir -p "$HOME/Library/Caches/DrawBlood/bench"
(
  set -e
  cd "$HOME/Library/Caches/DrawBlood/bench"
  gh release download v33.0.9 -R jgraph/drawio-desktop -p draw.io-arm64-33.0.9.zip
  gh release download v0.3.0 -R intergrado/diacraft -p diacraft-0.3.0-macos-arm64.zip
  echo '09e43392c2b9a52577babdb4da5ff8ff73d2ca61a663cbd08894a8ef2a776eda  draw.io-arm64-33.0.9.zip' | shasum -a 256 -c -
  echo 'b1edb6ae3ca2713c73914790f1239364c9a776b5541fc3a40e9b577268a7ff0f  diacraft-0.3.0-macos-arm64.zip' | shasum -a 256 -c -
  ditto -x -k draw.io-arm64-33.0.9.zip draw.io-33.0.9
  ditto -x -k diacraft-0.3.0-macos-arm64.zip .
)
python3 bench/measure.py
```

To cover the compressed grid and reproduce the extended draw.io timeout
used for the large files, run

```sh
python3 bench/measure.py --apps drawblood diacraft --files compressed
python3 bench/measure.py --apps drawio --files large compressed --extended
```

For the [same-session cross-check](RESULTS.md#same-session-cross-check),
use `python3 bench/measure.py --apps drawblood drawio --files large --extended`.
The 5 GiB RSS stop remains active with `--extended`.

Each run writes JSON Lines and two PNGs per completed trial in a new
`build/trials-*` directory. Inspect each pair for a visible diagram and a
changed scale. The detector is specific to these light, colored fixtures.
Reject a pair containing a splash, a modal or a false response. The runner
checks that the files keep the same SHA-256 throughout. It also hashes
the app's main executable after the timer stops. The reporter rejects
different recorded hashes for the same app in a series. Older records
have only the document hash. There are three
fresh processes per app and file, rotating the order. The OS file cache
is left warm. No project application has a special benchmark rendering mode.
Keep the benchmark window in front. The meter allows 1.5 seconds after the
first visible frame for activation. It records foreground status at the
initial probe, the number of foreground zoom commands and the worst dispatch
delay. If the app is in the background when a command is due, the meter stops
the trial with `focus_lost` and the runner stops the series.
Run `python3 bench/report.py build/trials-*/results.jsonl` for per-directory
medians. Keep the original data when reporting a repeat or interruption.

- **First diagram** starts just before process launch and ends at the first
  observed ScreenCaptureKit frame with the filename in the window title, a
  bright sidebar and at least 60 colored pixels in a common 440 × 258 pt
  canvas region. Stream attachment can miss earlier frames, so this is an
  upper bound. The JSON includes attachment time.
- **Usable** also requires a visible response to a targeted ⌘+ key press.
  `response_ms` is measured from launch. The reported first change can include
  the start of an animation. It does not measure when all pages finish loading.
- **Memory** samples the target process and descendants every 10 ms from
  launch through 750 ms after the zoom sequence. Each peak is the maximum
  simultaneous sum. RSS can count shared pages more than once. We also log
  the macOS physical footprint charge. Brief spikes between samples can be
  missed. The meter and WindowServer are outside the tree.
- **Zoom** starts 650 ms after the first response. Send five ⌘+ then five ⌘−
  at 50 ms intervals, six times. Count distinct canvas updates using the
  WindowServer display timestamps for three seconds (capture up to 60 Hz).
  A change needs at least 240 pixels with a summed absolute RGB difference
  of 36 or more. An animated step can yield several changes. A stalled app
  can coalesce steps. This measures visible updates during the same input,
  not GPU throughput. The default opening scale and zoom factors vary by app.
- A trial stops at 5 GiB sampled tree RSS, 8 GiB physical footprint, 90 seconds
  without a diagram or 15 seconds without a first zoom response. To investigate
  a timeout, rerun with `--extended` for 300 and 60 seconds respectively.
  Further trials of that app on that input are skipped. Report these as
  censored observations. A stopped run provides no completed peak or zoom rate.

## Alternating the grid sizes

Run these in sequence on the same desktop. Each command creates a new log
and a pair of captures per process. To reproduce the [size comparison](RESULTS.md#ten-times-the-blocks),
combine the three logs in order. The published `trial` values number the
pairs, from 1 to 3.

```sh
python3 bench/measure.py --apps drawblood --files medium large --trials 1
python3 bench/measure.py --apps drawblood --files large medium --trials 1
python3 bench/measure.py --apps drawblood --files medium large --trials 1
python3 bench/report.py bench/results/paired-sizes.jsonl
```

## Rebuild the README chart

The [results](RESULTS.md) use the [archived window logs](results/windows.jsonl).
From the repository root, recompute the medians and verify the figure with

```sh
mkdir -p build
python3 bench/report.py bench/results/*.jsonl bench/results/*.tsv
python3 bench/chart.py > build/Benchmark.svg
cmp build/Benchmark.svg docs/Benchmark.svg
```
