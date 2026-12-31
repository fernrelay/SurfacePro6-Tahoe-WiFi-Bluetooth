#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Surface Pro 6, public P1. Works only on an unmodified extracted copy.
set -euo pipefail
export LC_ALL=C
cd -- "$(dirname "$0")"
fail() { printf '\nSTOP: %s\n' "$1" >&2; exit 1; }
[ "$PWD" != / ] && [ "$PWD" != /boot/efi ] && [ "$PWD" != /efi ] || fail "Extract the package to an ordinary folder."
if [[ "$PWD" =~ ^/Volumes/[^/]+$ ]]; then fail "Run this in an extracted folder, away from any mounted EFI."; fi
[ "$#" -le 1 ] || fail "Optional argument: a local copy of your old config.plist"
dir=EFI/OC
file=$dir/config.plist
for item in EFI "$dir" "$file" Tools; do
    [ ! -L "$item" ] && [ -e "$item" ] || fail "Extract the entire ZIP into a new folder."
done
case "$(uname -s)" in
    Darwin) suffix=''; key=43cc5c78d663074de30e306627fa31836db6c92d542c06b33b9e3acdd1106cab
        checker=c76f907d5caad299889a2314ae68f03cd8538ad53f65a3c2c7c95ae0d0bb0b38
        digest() { /usr/bin/shasum -a 256 "$1" | awk '{print $1}'; } ;;
    Linux) suffix='.linux'; key=b0a4a3581c0f06b3ddce915165eb3a1726acfa876192fe9ee5ef9ea08a469ad8
        checker=3411f3b7e645f94c7ba602687d42ce6bf4e5ee560f50c3f2ca134e26dfe394ab
        digest() { sha256sum "$1" | awk '{print $1}'; } ;;
    *) fail "Use macOS or x86-64 Linux." ;;
esac
generator=Tools/macserial$suffix
validator=Tools/ocvalidate$suffix
before=713fc95e52645d6e460daf7d5ebae6006a86b91c7a07f296158721ed2cd84686
[ "$(digest "$file")" = "$before" ] || fail "Already prepared or modified. This tool will not overwrite it."
[ ! -L "$generator" ] && [ "$(digest "$generator")" = "$key" ] || fail "Check your macserial file."
[ ! -L "$validator" ] && [ "$(digest "$validator")" = "$checker" ] || fail "Check your ocvalidate file."
printf 'Surface Pro 6  /  P1 + S4     Local setup · 仅处理解压后的 EFI 副本\n'
if [ "$#" = 0 ] && [ ! -e MyConfig.plist ]; then
    pair=$("$generator" -m MacBookPro16,2 -n 1)
    sn=$(printf '%s' "$pair" | awk -F' *[|] *' 'NF==2 {print $1}')
    mlb=$(printf '%s' "$pair" | awk -F' *[|] *' 'NF==2 {print $2}')
    if [ -n "$suffix" ]; then uuid=$(cat /proc/sys/kernel/random/uuid); else uuid=$(/usr/bin/uuidgen); fi
    rom=$( { printf '\002'; head -c 5 /dev/urandom; } | base64 | tr -d '\n\r')
    echo "Generated a new offline test profile. 已生成本地测试信息。"
else
    old=${1:-MyConfig.plist}
    [ -f "$old" ] && [ ! -L "$old" ] || fail "Provide your old config as a regular file."
    if [ -z "$suffix" ]; then
        field() { /usr/bin/plutil -extract "PlatformInfo.Generic.$1" raw -o - -- "$old"; }
    else
        field() { python3 -c 'import sys,base64,plistlib
v=plistlib.load(open(sys.argv[1],"rb"))["PlatformInfo"]["Generic"][sys.argv[2]]
print(base64.b64encode(v).decode() if isinstance(v,bytes) else v)' "$old" "$1"; }
    fi
    [ "$(field SystemProductName)" = 'MacBookPro16,2' ] || fail "Different SMBIOS. Keep the original config and adapt a copy manually."
    sn=$(field SystemSerialNumber); mlb=$(field MLB); uuid=$(field SystemUUID); rom=$(field ROM)
    echo "Read only four profile values. 只迁移本机原有的四项信息。"
fi
[[ $sn =~ ^[A-Z0-9]{12}$ && $sn != W00000000001 && $sn != 000000000000 ]] || fail "Check the serial number."
[[ $mlb =~ ^[A-Z0-9]{17}$ && $mlb != M0000000000000001 && $mlb != 00000000000000000 ]] || fail "Check the MLB."
[[ $uuid =~ ^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$ && $uuid != 00000000-0000-0000-0000-000000000000 ]] || fail "Check the UUID."
[[ $rom =~ ^[a-zA-Z0-9+/]{8}$ && $rom != AAAAAAAA && $rom != ESIzRFVm && $rom != //////// ]] || fail "Check the six-byte ROM."
umask 077
tmp=$(mktemp "$dir/.p1-XXXXXXXX")
trap 'rm -f -- "$tmp"' EXIT
# Fixed template hash plus a strict character set. No XML parser changes other keys.
sn="$sn" mlb="$mlb" uuid="$uuid" rom="$rom" awk '
    { sub(/AAAAAAAA/,ENVIRON["rom"]); sub(/W00000000001/,ENVIRON["sn"])
      sub(/M0000000000000001/,ENVIRON["mlb"]); sub(/00000000-0000-0000-0000-000000000000/,ENVIRON["uuid"]); print }
' "$file" > "$tmp"
"$validator" "$tmp" >/dev/null || fail "OpenCore validation failed. Original intact."
[ "$(digest "$file")" = "$before" ] || fail "The template changed. Original left alone."
mv -f -- "$tmp" "$file"
echo "READY  /  已通过校验。只复制 EFI 文件夹到备用 FAT32 U 盘根目录。"
echo "Copy only EFI to the root of a spare FAT32 USB. Keep this copy private."
