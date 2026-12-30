#!/bin/sh
set -eu
cd "$(dirname "$0")"
test "$(uname -m)" = arm64 || { echo "DrawBlood requires Apple Silicon" >&2; exit 1; }
app=build/DrawBlood.app
contents=$app/Contents
icons=build/DrawBlood.iconset
mkdir -p "$contents/MacOS" "$contents/Resources" "$icons"
plutil -lint mac/Info.plist
blood build --frozen --release -o build/DrawBlood-arm64
lipo build/DrawBlood-arm64 -verify_arch arm64
mv build/DrawBlood-arm64 "$contents/MacOS/DrawBlood"
cp mac/Info.plist "$contents/"
cp examples/Dispatch.drawio "$contents/Resources/"
sips -s format png mac/DrawBlood.svg --out build/DrawBlood.png >/dev/null
for n in 16 32 128 256 512; do
    sips -Z "$n" build/DrawBlood.png --out "$icons/icon_${n}x$n.png" >/dev/null
    sips -Z "$((n * 2))" build/DrawBlood.png --out "$icons/icon_${n}x$n@2x.png" >/dev/null
done
iconutil -c icns "$icons" -o "$contents/Resources/DrawBlood.icns"
codesign --force --sign - --timestamp=none "$app"
codesign --verify --strict --deep "$app"
echo "$PWD/$app"
