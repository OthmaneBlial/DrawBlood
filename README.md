# DrawBlood

A read-only draw.io viewer in development for Apple Silicon Macs. Its goal is to
let you inspect a large existing diagram without keeping an editor's entire
working set in memory.

[draw.io Desktop issue 1758](https://github.com/jgraph/drawio-desktop/issues/1758)
describes a 20 MB family tree that used 2.6 GB at open and 6–7 GB after edits
on Windows. This is one user's report. Comparisons here will use the same files
and machine for each viewer.

## Run the window

The first milestone is a native window using Blood's `pkg/ui`. File loading
and measurements are still to come.

On an Apple Silicon Mac with macOS 15 or later, Xcode Command Line Tools and
[Blood](https://github.com/anomalyco/blood) 0.0.27 installed, run

```sh
blood pkg fetch
blood check
blood test
blood run
```

The compiler is pinned in `package.blood` and package contents in `package.lock`.
