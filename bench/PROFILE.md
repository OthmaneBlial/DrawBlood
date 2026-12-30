# Profiling DrawBlood

## What changed in the reader

We rebuilt [the first app](https://github.com/OthmaneBlial/DrawBlood/commit/88ca66a2ab4330f8349342bf0763c18564922b46)
and [`02b4543`](https://github.com/OthmaneBlial/DrawBlood/commit/02b45432141267b446598f241c4ed5430636bbe6)
with Blood 0.0.27. Both inspectors read the same 100,000 blocks and 99,999
connectors. We alternated which build ran first in each of seven pairs per
file. The table shows medians. These processes ran without a window.

| Input | Load before | Load after | Peak RSS before | Peak RSS after | RSS saved |
|---|---:|---:|---:|---:|---:|
| Plain XML | 148.5 ms | 129.0 ms | 138.4 MiB | **46.0 MiB** | 66.7% |
| Compressed | 195.4 ms | 197.3 ms | 167.3 MiB | **47.5 MiB** | 71.6% |

Load time covers `Book.load`, including parsing and resolving references.
Peak RSS covers the whole inspector. The compressed version used about
120 MiB less memory and took 1.9 ms longer to load. The [28 raw observations](results/02b4543/parser.tsv)
include both resident memory and physical footprint in bytes.

The [reader](../src/document.blood) now streams the page through the XML
scanner. Its [model builder](../src/model.blood) reserves one entry per ID,
even for forward references. It looks up plain styles directly in the XML
buffer, allocating a string on a cache miss. The parser drops its lookup
tables before the renderer builds the spatial index.

We also repeated the [zoom sweep](README.md#drawblood-zoom-profile) at
the same 480 scales, three times per build. All these measurements ran
offscreen with the desktop locked, so they exclude input and display
latency. The first two columns are medians of the per-run median and
nearest-rank p95. The other columns cover all frames.

| Renderer | Frame median | Frame p95 | Slowest frame | Over 16.67 ms |
|---|---:|---:|---:|---:|
| First build | 4.617 ms | 7.928 ms | 14.393 ms | 0 / 1,440 |
| `02b4543` | 4.825 ms | 7.371 ms | 14.389 ms | 0 / 1,440 |

The typical frame got slightly slower and the p95 improved. Both builds
exceeded 16.67 ms in [other conditions](#repeat-while-the-mac-was-in-use).
[Raw frame times](results/02b4543/) · [Live window results](RESULTS.md)

```sh
python3 bench/report.py bench/results/02b4543/*.tsv
```

## Earlier profiles

Compare [the first app build](https://github.com/OthmaneBlial/DrawBlood/commit/88ca66a2ab4330f8349342bf0763c18564922b46)
with the [optimized viewer](https://github.com/OthmaneBlial/DrawBlood/commit/e3270b285446b74c71381bfb59c7bb3520fd03ed).
To recompute the statistics from the archived data, run
`python3 bench/report.py bench/results/*.tsv` from the repository root.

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

### Repeat while the Mac was in use

We repeated the same paired experiments against
[`9e3028a`](https://github.com/OthmaneBlial/DrawBlood/commit/9e3028ab60ed6fb4dafde2ae545bc61fa5e9f4f6)
while other work continued on the desktop. Absolute times changed
substantially. Compare builds within each series. The [20 reader timings
and 2,880 frames](results/desktop-in-use/) are separate from the first series.

| Reader | Load before | Load after | RSS before | RSS after |
|---|---:|---:|---:|---:|
| Plain XML | 252.6 ms | 239.6 ms | 138.7 MiB | 48.8 MiB |
| Compressed | 302.7 ms | 258.1 ms | 167.6 MiB | 49.3 MiB |

| Renderer | Frame median | Frame p95 | Slowest frame | Over 16.67 ms |
|---|---:|---:|---:|---:|
| First build | 9.405 ms | 17.196 ms | 135.203 ms | 124 / 1,440 |
| Later build | 9.433 ms | 18.085 ms | 120.370 ms | 99 / 1,440 |

The later build used less memory and missed the 16.67 ms threshold fewer
times. Its median and p95 were slower in this repeat. Both builds use
Blood. The memory difference measures the effect of changes to the reader,
including how it reserves storage and streams compressed input.

```sh
python3 bench/report.py bench/results/desktop-in-use/*.tsv
```

### Live allocator snapshots

The resident column of `MALLOC_LARGE (empty)` in `vmmap -summary` fell
from **94.7 to 4.6 MiB** on the plain grid and from **99.9 to 4.6 MiB**
on its compressed equivalent. These figures describe empty large allocations
left resident at the end of one instrumented run per build and file. They
are separate from peak RSS over a complete launch.

The two six-second captures on `9e3028a` showed no AppKit menu-throttling
frames among 4,692 and 4,914 main-thread samples. See the [interactive
results](RESULTS.md#what-changed-since-the-first-build) for the regression.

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
python3 bench/pages.py --reader > build/parser.tsv
python3 bench/report.py build/parser.tsv
```

The inspector prints file, page, visible blocks, visible connectors,
simplified elements and load time in microseconds. The two memory columns
in `parser.tsv` are bytes. To inspect the running viewer, build a release
binary with symbols, capture samples during launch and several zoom sweeps,
then inspect the allocator. Repeat for `grid-z.drawio` and the older source.

```sh
xcrun swiftc -O bench/profile.swift -o build/profile
blood build --frozen --release --symbols -o build/DrawBlood-profile
build/profile grid > build/grid.vmmap
build/profile grid-z > build/grid-z.vmmap
```

The [driver](profile.swift) requires Accessibility permission for the
terminal. It starts `sample` for six seconds at 1 ms intervals. After
1.4 seconds it sends the process it launched four rounds of 20 zoom-out
and 20 zoom-in commands at 22 ms intervals. It takes a `vmmap` snapshot
and terminates that viewer. To repeat with the earlier build, compile it
from `$older` into the same profile binary path first. Save the original
`.sample` and `.vmmap` logs before repeating. The logs can contain local
paths. The repository includes only timings and aggregate observations.
