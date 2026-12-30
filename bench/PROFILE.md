## Profiling DrawBlood

Compare [the first app build](https://github.com/OthmaneBlial/DrawBlood/commit/88ca66a2ab4330f8349342bf0763c18564922b46)
with the [optimized viewer](https://github.com/OthmaneBlial/DrawBlood/commit/e3270b285446b74c71381bfb59c7bb3520fd03ed).
The compiled application code is the same as the final release. The other
changes concern the measurement tools and documentation.

### Active page

Five pairs of release-mode inspector runs per file, alternating the two builds.
The first number is the median of the time inside `Book.load`, including
parsing and resolving the model. The second number is the median maximum
RSS of the whole inspector process from `/usr/bin/time -l`. No window,
spatial index, font atlas or GPU resources are involved here.

| 100k encoding | Load before | Load after | RSS before | RSS after |
|---|---:|---:|---:|---:|
| XML | 145.6 ms | 134.8 ms | 138.6 MiB | 47.7 MiB |
| Compressed | 195.6 ms | 200.5 ms | 167.4 MiB | 55.3 MiB |

[All 20 observations](results/parser.tsv). Compressed loading took about
5 ms longer in this series. The main improvement was memory usage.

During a six-second `sample` capture with large zoom changes, the first build
spent time decoding a full percent-encoded buffer, scanning XML attributes
and moving data. `vmmap -summary` showed 94.7 MiB of resident empty large
allocations after opening the plain grid. The new reader reserves cell
storage from observed density, feeds the XML scanner incrementally, and
inflates the selected page in chunks. Each chunk carries up to two bytes of a
split percent escape into the next read.

### Zoom

Profiling the overview also showed repeated sRGB color mixing for thousands
of tiles. The viewer now mixes overview colors once per style and keeps one
thumbnail texture for the current page. During calibration, the first frame
with 3.75 pt labels crossed 16.67 ms in three sweeps. The 4.5 pt threshold
reduces the number of labels introduced at once.

Three paired [offscreen sweeps](README.md#drawblood-zoom-profile) per build.
Each number is a median of the three per-run statistics, except the last
two columns which cover all 1,440 frames. Percentiles use nearest ranks.

| Build | Frame median | Frame p95 | Slowest frame | Over 16.67 ms |
|---|---:|---:|---:|---:|
| First | 4.191 ms | 7.740 ms | 20.728 ms | 2 / 1,440 |
| Optimized | 3.539 ms | 7.947 ms | 29.021 ms | 1 / 1,440 |

Typical frame time improved. The 95th percentile and the single slowest
frame were higher in the final series. The [per-frame logs](results/) measure
the Metal work offscreen. Live window measurements include application
event handling and the display compositor.

## Repeat this profile

Follow the [setup and zoom instructions](README.md) to create the grid,
the current renderer and a temporary checkout in `$older`. Alternate the
two builds in a quiet session. Leave the system file cache warm.

```sh
here="$PWD"
(cd "$older" && blood build --frozen --release drawblood.inspect.main -o "$here/build/inspect-baseline")
for run in 1 2 3; do
  build/render-baseline build/grid.drawio --sweep > "build/zoom-baseline-$run.tsv"
  build/render build/grid.drawio --sweep > "build/zoom-release-$run.tsv"
done
python3 bench/report.py build/zoom-*.tsv
for file in build/grid.drawio build/grid-z.drawio; do
  for run in 1 2 3 4 5; do
    /usr/bin/time -l build/inspect-baseline "$file"
    /usr/bin/time -l build/inspect "$file"
  done
done
```

The inspector prints file, page, visible blocks, visible connectors,
simplified elements and load time in microseconds. The two memory columns
in `parser.tsv` are bytes. To inspect the running viewer, build a release
binary with symbols, capture samples during launch and several zoom sweeps,
then inspect the allocator. Repeat for `grid-z.drawio` and the older source.

```sh
blood build --frozen --release --symbols -o build/DrawBlood-profile
build/DrawBlood-profile "$PWD/build/grid.drawio" &
pid=$!
sample "$pid" 6 1 -file build/DrawBlood.sample
vmmap -summary "$pid"
```

For the interactive sample, start the zoom after about 1.4 seconds. The
recorded input was four rounds of 20 zoom-out and 20 zoom-in key presses
at 22 ms intervals. These diagnostic captures run separately from timed
trials. They can contain local paths, so the repository contains only the
aggregated observations and the timing logs.
