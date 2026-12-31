#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
app="out/Surface Control.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
flags=(-target x86_64-apple-macos14.0 -std=c++17 -fobjc-arc -fblocks -Wall -Wextra -Werror=return-type -Wno-unused-parameter -Wno-deprecated-declarations -O2 -fvisibility=hidden)
libs=(-framework Cocoa -framework AppKit -framework Foundation -framework IOKit -framework Carbon -framework CoreFoundation -framework CoreGraphics -framework ApplicationServices -framework QuartzCore -framework ServiceManagement -lobjc -lSystem -lc++)
exe="$app/Contents/MacOS/SurfaceControl"
if [[ $(uname -s) = Darwin ]]; then
    xcrun clang++ "${flags[@]}" app/main.mm -o "$exe" "${libs[@]}"
    cp app/Info.plist "$app/Contents/"
    cp app/Panel.icns "$app/Contents/Resources/"
    /usr/bin/codesign --force --sign - --timestamp=none "$app"
else
    base="${DARWIN_ROOT:-$HOME/.swiftpm/swift-sdks/darwin.artifactbundle}"
    SDK="${SDK:-$base/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX27.0.sdk}"
    clang++ "${flags[@]}" -isysroot "$SDK" -c app/main.mm -o out/main.o
    "$base/toolset/bin/ld64.lld" -arch x86_64 -platform_version macos 14.0 27.0 -syslibroot "$SDK" -adhoc_codesign "${libs[@]}" out/main.o -o "$exe"
    cp app/Info.plist "$app/Contents/"
    cp app/Panel.icns "$app/Contents/Resources/"
    signer="${RCODESIGN:-$(command -v rcodesign || true)}"
    if [[ -x "$signer" ]]; then
        "$signer" sign "$app"
    else
        echo "Missing verified apple-codesign 0.29.0 executable for complete bundle sealing." >&2
        exit 1
    fi
fi
file "$exe"
