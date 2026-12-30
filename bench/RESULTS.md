# Window measurements

The test Mac had an Apple M2, 16 GiB of unified memory and macOS 26.6
(25G72). Each application ran natively on arm64 in an 1180 × 760 pt window.
The comparison uses draw.io Desktop 33.0.9 and DiaCraft 0.3.0. Each trial
launched a new process. The filesystem cache stayed warm.

## A 100,000-block diagram

[DrawBlood `02b4543`](https://github.com/OthmaneBlial/DrawBlood/commit/02b45432141267b446598f241c4ed5430636bbe6)
showed the first blocks in **722 ms** and the first visible zoom in
**883 ms** on the plain XML file. The three zoom responses ranged from 840
to 911 ms. All three bursts produced 60 visible changes.

| Application | File | Completed | Visible | Usable | Peak RSS | Peak footprint | Changes / 3 s | Gap |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| DrawBlood | XML | 3/3 | 722 ms | 883 ms | 141.3 MiB | 85.6 MiB | 60 | 76 ms |
| draw.io Desktop | XML | 3/4 | 42,987 ms | 46,474 ms | 4,735.0 MiB | 6,890.1 MiB | 0 | 3,000 ms |
| DiaCraft | XML | 0/2 | Memory error | — | — | — | — | — |
| DrawBlood | Compressed | 3/3 | 980 ms | 1,188 ms | 141.5 MiB | 80.4 MiB | 60 | 68 ms |
| draw.io Desktop | Compressed | 1/2 | 44,277 ms | 47,414 ms | 4,919.2 MiB | 6,942.1 MiB | 0 | 3,000 ms |
| DiaCraft | Compressed | 0/2 | Memory error on retry | — | — | — | — | — |

The ratio in the README is 46,474 / 883. The RSS reduction is
1 − (DrawBlood peak / draw.io Desktop peak). The two medians use the
same XML input. Each horizontal trace represents one complete run.
The printed update counts are medians. The large XML series used separate
sessions on the same Mac. The editor trials ran earlier in the day. The
DrawBlood trials ran after the keyboard fix. The compressed input was more
variable, with zoom responses of 978, 1,188 and 2,225 ms. All three count
toward the median.

The compressed draw.io Desktop entry is **one completed run**. The second
run crossed the meter's 5 GiB RSS cutoff after 27.577 s, before a diagram
was detected. We stopped the series at that point. The first DiaCraft
capture ended after 13.950 s with a capture error. On retry, we observed
a message reporting insufficient memory to open `grid-z.drawio`. No timing
or memory ratio uses these incomplete attempts.

[Raw trials](results/windows.jsonl) · [Initial DrawBlood build](results/windows-baseline.jsonl)

```sh
python3 bench/report.py bench/results/windows*.jsonl
python3 bench/chart.py > build/Benchmark.svg
```

### Same-session cross-check

We repeated the 100k XML comparison with both applications in one session.
DrawBlood went first, followed by draw.io Desktop. The runner reversed
the order for the next pair. Both programs used the same window and input,
with foreground checks and executable hashes in every record.

| App | Completed | Visible | Usable | Peak RSS | Changes / 3 s | Gap |
|---|---:|---:|---:|---:|---:|---:|
| DrawBlood | 3/3 | 514 ms | 586 ms | 140.0 MiB | 60 | 67 ms |
| draw.io Desktop | 1/2 | 40,971 ms | 43,743 ms | 5,081.8 MiB | 0 | 3,000 ms |

The second editor launch crossed 5 GiB RSS after 27.742 s. The runner
stopped that process and skipped the third editor launch. Only one pair
completed, so the README comparison still uses the original three
successful launches per application.

[Five raw attempts](results/same-session.jsonl) · [Run the comparison](README.md#window-measurements)

## Where all three opened the file

We tested the first page of [a public draw.io example](#inputs) and a
10,000-block version of the grid. Each viewer started first, second and
third once on each input. All 18 trials completed. We checked both frames
from each run for a diagram and a change of scale.

| Input | Application | Visible | Usable | Peak RSS | Peak footprint | Changes / 3 s | Gap |
|---|---|---:|---:|---:|---:|---:|---:|
| Public example | DrawBlood | 592 ms | 733 ms | 102.1 MiB | 40.9 MiB | 60 | 80 ms |
| Public example | draw.io Desktop | 3,264 ms | 3,404 ms | 751.5 MiB | 467.1 MiB | 60 | 82 ms |
| Public example | DiaCraft | 4,783 ms | 4,859 ms | 232.6 MiB | 154.6 MiB | 103 | 54 ms |
| 10k XML | DrawBlood | 1,236 ms | 1,502 ms | 105.5 MiB | 44.6 MiB | 60 | 65 ms |
| 10k XML | draw.io Desktop | 10,619 ms | 11,567 ms | 1,759.0 MiB | 1,442.1 MiB | 0 | 3,000 ms |
| 10k XML | DiaCraft | 6,824 ms | 7,149 ms | 777.6 MiB | 694.7 MiB | 59 | 121 ms |

DiaCraft animated the zoom on the public file and showed more steps than
we sent. Its import notice stayed on screen as the drawing changed scale.
DrawBlood flagged 31 simplified elements on that page.

DrawBlood took longer to reach the first zoom here on 10k blocks than in
the separate 100k series. The median time just to attach the capture stream
to DrawBlood also rose from 602 to 885 ms. The raw results include the
wait for capture. System load varied. These are separate observations,
so a difference between the two runs cannot establish a scaling curve.

Zoom commands were scheduled 50 ms apart. They were up to 562 ms late in
one 10k draw.io run. The three draw.io bursts on this file produced 0, 0
and 1 detected changes. The meter sampled memory at a nominal 10 ms
interval with a worst observed gap of 194 ms in these 18 runs.

## Ten times the blocks

We repeated the two XML sizes back to back with the same DrawBlood binary.
The first pair ran small then large. The next pair reversed the order. The
third ran small then large again. Each launch used a fresh process. The
100k file took longer in every pair.

| Grid | First zoom in each pair | Median | Peak RSS | Updates in 3 s | Longest pause |
|---|---|---:|---:|---:|---:|
| 10,000 blocks | 456, 473, 461 ms | **461 ms** | 105.8 MiB | 60 | 67 ms |
| 100,000 blocks | 602, 605, 578 ms | **602 ms** | 140.8 MiB | 60 | 75 ms |

Ten times as many blocks added **141 ms** to the median wait and
about **35 MiB** to median peak RSS in this repeat. Both grids have the
same local density, so the first view contains the same number of
blocks. The meter attached sooner in this repeat. We keep the original
three-app comparison separate.

[Six measurements in launch order](results/paired-sizes.jsonl) · [Repeat the paired run](README.md#alternating-the-grid-sizes)

## The frames we timed

These are the two frames recorded by the meter in the run with the
median time to first zoom for each application. The timestamps start at
process launch. Both windows opened the same `grid.drawio`. Click a frame
to inspect it at full size.

| First diagram | First visible zoom |
|---|---|
| **DrawBlood · 747 ms** | **DrawBlood · 883 ms** |
| ![DrawBlood at 100% showing the first rows](results/frames/drawblood-open.png) | ![DrawBlood showing the same rows at 125%](results/frames/drawblood-zoom.png) |
| **draw.io Desktop · 42,987 ms** | **draw.io Desktop · 46,474 ms** |
| ![draw.io showing the grid at 1%](results/frames/drawio-open.png) | ![draw.io at 2% with a taller grid](results/frames/drawio-zoom.png) |

DiaCraft displayed a [memory error](results/frames/diacraft-error.png)
instead of the grid. We captured that message separately during its
second attempt. The [raw records](results/windows.jsonl) identify the
completed pairs as DrawBlood trial 3 and draw.io trial 3.

## What the numbers mean

Each column reports the median of completed trials. The raw records include
the input SHA-256, timestamps and memory samples’ peak values. For details,
see the [measurement procedure](README.md#window-measurements).

- **Visible** is the time from launch to the first captured diagram frame.
  The window can appear before the capture stream attaches.
- **Usable** is also measured from launch. It includes a visible change of
  scale in response to the first zoom command.
- **RSS** is the peak sampled resident memory of the application and its
  child processes. Shared pages can be counted more than once. The macOS
  physical footprint is a separate accounting measure.
- **Changes** counts visible canvas updates during 60 zoom commands over
  three seconds. **Gap** is the longest time without a change, including
  the beginning and end of that interval. More than 60 changes are possible
  when the viewer animates a zoom step. A gap of 3,000 ms means no change was
  detected in that interval.

The viewers choose different opening scales and zoom increments. DrawBlood
opens the large grid at 100%, draw.io Desktop at 1%. DrawBlood starts with
a readable section and uses an overview when zoomed out.
These numbers compare the experience of opening and navigating the same
files. They do not measure editing, exact visual parity, display refresh rate
or the cost of drawing every object at once.

## What changed since the first build

[The first app build](https://github.com/OthmaneBlial/DrawBlood/commit/88ca66a2ab4330f8349342bf0763c18564922b46)
took 1,117 ms to show the first zoom and peaked at 232.4 MiB RSS on
the plain grid. For the compressed file it took 1,065 ms and peaked at
261.3 MiB. These were medians of three runs per file on the same Mac.
The release used less memory on both inputs. Its median first zoom was
234 ms quicker on XML and 123 ms slower on compressed input. The [profile](PROFILE.md)
separates reader memory from drawing costs.

### Where the two-second pause came from

The first version gave 60 visible changes in three seconds on each input.
When we added native menu shortcuts in the [`4138880` build](https://github.com/OthmaneBlial/DrawBlood/commit/4138880bbc1fa8e19bbcbb72c9e99c23eac7ca59), the first zoom still worked. Holding
a steady rhythm of zoom commands made the picture stop moving.

| Keyboard path on the 100k XML grid | Completed runs | Updates in 3 s | Longest pause |
|---|---:|---:|---:|
| [AppKit menu shortcuts](results/zoom-menu.jsonl) | 3 | 11 | 2,439 ms |
| [Direct key handling, first check](results/shortcut-probe.jsonl) | 1 | 60 | 74 ms |
| [Direct key handling, release](results/windows.jsonl) | 3 | 60 | 76 ms |

In a separate five-second capture, **3,893 of 4,151 main-thread samples**
were in AppKit's repeated menu-item throttle. [The fix](https://github.com/OthmaneBlial/DrawBlood/commit/6ed2de8669fd4ff24b549596b30d81a8d5260bd3)
keeps clickable menu actions and lets Blood receive the zoom keys directly.
The [next two profiles](PROFILE.md#live-allocator-snapshots) contained no
samples in that throttle.

The first check after the fix is a single observation. The other rows give
medians. [Four interrupted probes](results/interrupted.jsonl) lost the
foreground during calibration and follow-up checks. We excluded them
from the table.

## Inputs

| File | Blocks | Connectors | Source |
|---|---:|---:|---|
| `automated-layouts.drawio` | 42 | 28 | [Public draw.io example](https://github.com/jgraph/drawio-diagrams/blob/844e04e13de45dec8e5c57b503b66ef859517bca/blog/automated-layouts.drawio) |
| `grid-10k.drawio` | 10,000 | 9,999 | Generated XML |
| `grid.drawio` | 100,000 | 99,999 | Generated XML |
| `grid-z.drawio` | 100,000 | 99,999 | Same model, compressed |

## One page out of ten

We combined ten copies of the 100k grid into a single 341,842,541-byte
document. Each page has a distinct ID, title and first block. The test
starts a fresh process, indexes the document, loads the requested page
directly and saves a 2360 × 1520 px image of the 1180 × 760 pt workspace.
It includes the thumbnail and PNG export. This is a separate measurement
from the live window comparison.

| Document | Total blocks | Page opened | Median peak RSS |
|---|---:|---:|---:|
| 34.2 MB | 100,000 | 1 of 1 | 113.8 MiB |
| 341.8 MB | 1,000,000 | 1 of 10 | 114.9 MiB |
| 341.8 MB | 1,000,000 | 10 of 10 | 115.2 MiB |

[Nine raw measurements](results/catalog.csv) · [Open the page 10 image](../docs/Grid.png) · [Repeat the test](README.md#on-demand-loading)

In a [second series on `02b4543`](results/02b4543/catalog.csv) the three
peaks were **112.1, 112.6 and 112.6 MiB**. All three exports of page 10
matched the earlier PNG byte for byte.

The first pass still reads the file to locate page boundaries. Only
the requested page becomes an in-memory graph. This test measures one
100,000-block page at a time.

## Does memory grow as you change pages?

We ran the [page-switching test](README.md#page-switching) on
[`9e3028a`](https://github.com/OthmaneBlial/DrawBlood/commit/9e3028ab60ed6fb4dafde2ae545bc61fa5e9f4f6).
Every five page loads included both versions of the large grid, a broken
page and a return to the small diagram. Search stayed active. The app
presented each frame to an offscreen Metal surface. These peaks belong to a
separate test process, so compare them only within this table.

| Page loads | 100k page visits | Process runs | Peak RSS |
|---:|---:|---:|---:|
| 5 | 2 | 3 | 89.1 MiB |
| 50 | 20 | 3 | 98.2 MiB |
| 500 | 200 | 1 | 98.8 MiB |

[All seven observations](results/pages.txt). The short tests use medians.
The long run included a `vmmap` snapshot. The file hash remained unchanged.
The viewer keeps a camera position for each visited page and one active
model. This experiment covers repeated visits to the same six-page book.

## Interpreting incomplete runs

The first 90-second attempt to open `grid.drawio` in draw.io Desktop timed
out. Three subsequent attempts completed with extended time limits. They
responded to the initial zoom probe, but the meter detected no canvas change
during the following three-second burst. This observation is limited to the
measurement window.

DiaCraft reported insufficient memory on two attempts to open the plain
100,000-block file. The meter reached its opening timeout without a diagram.
Memory recorded while displaying that error is excluded from successful
peak comparisons.

Foreground checks were added after a calibration series was interrupted by
a change of focus. Early trials predate the foreground counters. The meter
targets the launched process and captures just its window. Paired images are
reviewed locally for the actual diagram and a changed scale. A splash screen,
a modal or a transition unrelated to zoom invalidates a trial.

## Motivation

A [draw.io Desktop user](https://github.com/jgraph/drawio-desktop/issues/1758)
reported 2.6 GB of memory at open and 6–7 GB after editing a 20 MB family
tree on Windows. The report motivated this project. None of those figures
enter the measurements or ratios above.
