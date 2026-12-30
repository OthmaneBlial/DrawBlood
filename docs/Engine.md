# How DrawBlood opens a diagram

A first pass reads the file in 1 MiB chunks to index page names and byte
offsets. Switching pages saves the current position and scale and drops the
previous graph before parsing the next. Opening another file clears the saved
views. Nothing is written to the source file.

Plain XML and Base64 pages stream in 64 KiB reads. A split Base64 group or
percent escape carries over to the next read. Inflation feeds the XML parser
through two 64 KiB buffers. CDATA and XML stored as escaped text also stream.
The scanner can retain an unfinished XML token. The style lookup holds up to
4,096 keys of at most 2 KiB each during parsing. A style attribute larger
than 64 KiB gets a placeholder so the reader can skip copying large embedded
images.

For labels with `placeholders="1"`, the reader looks up fields on the object
and then its parents. This happens after references resolve, so a group can
appear after its children in the XML. The parser budgets 16 MiB for field
data including a per-field allowance, limits a value to 64 KiB and bounds
the expanded labels to 256 MiB per page. Missing or dynamic fields stay
visible with a warning. Field lookups are dropped before drawing.

A spatial index of up to 128 × 96 tiles selects visible cells. A connector
that crosses many tiles gets one entry. Line segments are clipped to the
canvas before drawing. Dense views show a block overview and omit individual
wires. Zoom in to restore detail. Labels below 4.5 pt are skipped. Displayed
labels are limited to 4,096 UTF-8 bytes and 32 lines. Search uses the full
plain text. The navigator keeps at most one 412 × 256 RGBA thumbnail. When a
page would fit below 35% zoom, the viewer starts near the first visible block
at 100% if available.

The parser limits a page to 256 MiB of stored payload and 256 MiB of inflated
data, one million cells and 128 levels of graph references. A file can contain
up to 10,000 pages. Total process memory also depends on the model and renderer.
The viewer, document reader, model, search and painting are in Blood. Small
[macOS bridges](../mac) provide the file picker, Finder events, menu commands,
pinch gestures and the system DEFLATE decoder.

## What the index saves

The [100k grid](../bench/README.md#input-and-model-checks) has 199,999
drawable cells. In the initial 1180 × 760 pt window, the spatial query
returns **40 blocks and 44 connectors** for the main canvas. This includes
padding for strokes and arrowheads. The navigator uses a separate thumbnail.
The whole active graph is still available for search.

We compared the [tile query](../src/viewport.blood) with a linear scan
written in the same language, on the same in-memory page. Both return
exactly the same ordered cell IDs. At 500 positions across the grid at 100%
zoom, the median query took **5.96 µs with the index and 476.60 µs with the
scan**. The timings cover just the selection step. They exclude loading,
building the index and drawing the result. A [repeat on `02b4543`](../bench/results/02b4543/visibility.tsv)
returned the same IDs in both paths and measured **5.50 µs and 463.19 µs**.

To repeat the [experiment](../bench/visibility.blood) after generating
`build/grid.drawio`, run

```sh
blood build --frozen --release drawblood.visibility.main -o build/visibility
build/visibility build/grid.drawio > build/visibility.tsv
python3 bench/report.py build/visibility.tsv
```

[Raw timings](../bench/results/visibility.tsv) are in nanoseconds. Position
zero is the opening view, excluded from the percentiles. The other positions
form a 25 × 20 grid. The order of the two lookups alternates at each position.

## Source map

| Starting point | Responsibility |
|---|---|
| [document.blood](../src/document.blood) | Find page boundaries, recheck file metadata and stream the requested page. |
| [model.blood](../src/model.blood) and [styles.blood](../src/styles.blood) | Parse cells, intern styles and reduce rich labels to searchable text. |
| [geometry.blood](../src/geometry.blood) | Resolve parent references, relative coordinates, ports, waypoints and edge labels. |
| [viewport.blood](../src/viewport.blood) | Project the camera, query tiles and find matching labels. |
| [paint.blood](../src/paint.blood) | Clip visible geometry and submit shapes and text to Metal through Blood. |
| [viewer.blood](../src/viewer.blood) | Own the active page and camera, search results and rendering notes. |
| [interface.blood](../src/interface.blood) and [sidebar.blood](../src/sidebar.blood) | Lay out the workspace, page list, search and navigator. |
| [main.blood](../src/main.blood) | Run the native window and dispatch events. |

The [tests](../tests) use in-memory files and headless scenes. See the
[benchmark guide](../bench/README.md) for measurements on real files.
