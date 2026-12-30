#!/bin/sh
set -eu
mkdir -p build
xcrun clang -O2 -Wall -fobjc-arc -framework AppKit -framework ScreenCaptureKit \
    -framework CoreMedia -framework CoreVideo -framework ApplicationServices bench/meter.m -o build/meter
