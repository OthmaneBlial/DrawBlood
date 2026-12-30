# DrawBlood

## Platform

Native macOS on Apple Silicon. Blood 0.0.27 and its GPU-backed `pkg/ui`.

## Purpose

People with existing draw.io files need to find text, follow a connection and
move between a local detail and the full page. Treat the original file as
read-only. A library of complex diagrams matters more than a particular sample.

## Constraints

Keep a single page in memory. Load pages on request, limit caches and skip
off-screen content. Keep names, geometry, group relations and connection
endpoints inspectable. Indicate where the renderer substitutes or omits content.

Measure responsiveness and process memory using the same Mac and inputs for
each viewer. Treat third-party reports as motivation only.
