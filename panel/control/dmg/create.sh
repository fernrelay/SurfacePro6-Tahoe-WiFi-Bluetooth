#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Portable macOS packaging recipe for the same installed app. Finder layout may differ.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -s) == Darwin ]] || { echo "Use macOS for hdiutil."; exit 1; }
app="out/Surface Control.app"
version=$(/usr/bin/plutil -extract CFBundleShortVersionString raw -o - "$app/Contents/Info.plist")
[[ "$version" == "1.1.1" || "$version" == "1.1.0" ]] || exit 1
[[ "$version" != 1.1.0 ]] || version=1.1
dest="$PWD/out/SurfaceControl-P$version.dmg"
[[ ! -e "$dest" && ! -L "$dest" ]] || { echo "Output already exists"; exit 1; }
/usr/bin/codesign --verify --strict "$app"
work=$(/usr/bin/mktemp -d)
trap 'rm -rf -- "$work"' EXIT
/usr/bin/ditto "$app" "$work/Surface Control P1.app"
ln -s /Applications "$work/Applications"
/usr/bin/hdiutil create -fs HFS+ -srcfolder "$work" -volname "Surface Control P$version" -format UDZO "$dest"
/usr/bin/hdiutil verify "$dest"
shasum -a 256 "$dest"
