# DrawBlood

A read-only draw.io viewer in development for Apple Silicon Macs. Its goal is to
let you inspect a large existing diagram without keeping an editor's entire
working set in memory.

[draw.io Desktop issue 1758](https://github.com/jgraph/drawio-desktop/issues/1758)
describes a 20 MB family tree that used 2.6 GB at open and 6–7 GB after edits
on Windows. This is one user's report. Comparisons here will use the same files
and machine for each viewer.

## Try the viewer

Run the app to explore the three pages in [Dispatch](examples/Dispatch.drawio).
Use ⌘O to open a local compressed or plain XML diagram. Drag to pan, pinch to
zoom, press ⌘0 to fit or ⌘F to find text on the current page. Open the rendering
notes in the status bar to locate approximated shapes.

On an Apple Silicon Mac with macOS 15 or later, Xcode Command Line Tools and
[Blood](https://github.com/anomalyco/blood) 0.0.27 installed, run

```sh
blood pkg fetch
blood check
blood test
./build.sh
open build/DrawBlood.app
```

The compiler is pinned in `package.blood` and package contents in `package.lock`.

[Reproduce the corpus checks and window measurements](bench/README.md).
