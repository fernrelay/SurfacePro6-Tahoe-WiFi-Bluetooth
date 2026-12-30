#!/usr/bin/env python3
"""Compare a copy of OC against the S2, S3 or S4 wireless recipe."""

# SPDX-License-Identifier: GPL-2.0-only
import argparse
import hashlib
import plistlib
import re
import sys
from pathlib import Path
from xml.parsers.expat import ExpatError

if __package__ in ("", None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.prepare import INFO_SHA, KEXT_SHA, S3_INFO_SHA, S3_KEXT_SHA, S4_INFO_SHA, S4_KEXT_SHA

APPLE = "7C436110-AB2A-4BBB-A880-FE41995C9F82"
S2 = "com.xiufeng-dev.AirportMarvell"
FIX = "as.acidanthera.BlueToolFixup"
LILU = "as.vit9696.Lilu"
USB = "com.dhinakg.USBToolBox.kext"
MAP = "com.dhinakg.USBToolBox.map"
LEGACY = "brainworks.driver.MarvellW8897"
BT_SHA = "f3244382a43866138ff449b14f1e54fb069ad3e4b14cbc753858650efdbbce52"


def inside(root, value):
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise ValueError
    candidate = (root / value).resolve(strict=True)
    if not candidate.is_relative_to(root) or candidate == root:
        raise ValueError
    return candidate


def matches(path, sha):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == sha


def audit(root, variant="S2"):
    """Only print named checks. Never echo a plist field or path from the input."""
    root = root.resolve(strict=True)
    cfg = plistlib.loads(inside(root, "config.plist").read_bytes())
    kexts = inside(root, "Kexts")
    entries = {}
    conflicting = False
    ok = True

    def check(name, state):
        nonlocal ok
        print("[match]" if state else "[check]", name)
        ok = ok and bool(state)

    for i, entry in enumerate(cfg["Kernel"]["Add"]):
        if entry["Enabled"] is False:
            continue
        if entry["Enabled"] is not True:
            raise ValueError
        bundle = inside(kexts, entry["BundlePath"])
        info = inside(bundle, entry["PlistPath"])
        fields = plistlib.loads(info.read_bytes())
        bid = fields["CFBundleIdentifier"]
        if not isinstance(bid, str) or not bid:
            raise ValueError
        entries.setdefault(bid, []).append((i, entry, fields, bundle, info))
        if bid == LEGACY or (
            bid != S2
            and re.search(
                r"AirportMarvell|MarvellW8897|AirportItlwm|(^|[./])itlwm(\.kext|$)",
                bid + " " + entry["BundlePath"],
                re.IGNORECASE,
            )
        ):
            conflicting = True
    check("No enabled legacy or second known Wi-Fi provider", not conflicting)
    for bid, label in ((LILU, "Lilu"), (S2, "AirportMarvell"), (FIX, "BlueToolFixup")):
        check("Exactly one enabled " + label, len(entries.get(bid, [])) == 1)
    if not all(len(entries.get(k, [])) == 1 for k in (LILU, S2, FIX)):
        return False
    lilu = entries[LILU][0]
    check(
        "Lilu 1.7.2 before BlueToolFixup",
        lilu[2]["CFBundleVersion"] == "1.7.2" and lilu[0] < entries[FIX][0][0],
    )
    print(
        "[note] USBToolBox and map entries present"
        if USB in entries and MAP in entries
        else "[note] Verify your own internal USB port mapping"
    )
    if variant not in ("S2", "S3", "S4"):
        raise ValueError
    wifi_path, wifi_sha, metadata_sha = {
        "S2": ("SP6W2", KEXT_SHA, INFO_SHA),
        "S3": ("SP6W3", S3_KEXT_SHA, S3_INFO_SHA),
        "S4": ("SP6W4", S4_KEXT_SHA, S4_INFO_SHA),
    }[variant]
    for bid, label, exe, sha in (
        (S2, wifi_path, "AirportMarvell", wifi_sha),
        (FIX, "BlueToolFixup", "BlueToolFixup", BT_SHA),
    ):
        _, entry, fields, bundle, info = entries[bid][0]
        check(
            label + " reference paths",
            entry["BundlePath"] == label + ".kext"
            and entry["PlistPath"] == "Contents/Info.plist"
            and entry["ExecutablePath"] == "Contents/MacOS/" + exe
            and fields["CFBundleExecutable"] == exe,
        )
        check(
            label + " x86_64, Darwin 25.0.0 to 25.99.99",
            entry["Arch"] == "x86_64"
            and entry["MinKernel"] == "25.0.0"
            and entry["MaxKernel"] == "25.99.99",
        )
        check(label + " executable SHA-256", matches(inside(bundle, entry["ExecutablePath"]), sha))
        if bid == S2:
            check(variant + " Info.plist SHA-256", matches(info, metadata_sha))
        else:
            check("BlueToolFixup 2.7.2", fields["CFBundleVersion"] == "2.7.2")
    args = cfg["NVRAM"]["Add"].get(APPLE, {}).get("boot-args", "").split()
    check(
        "Reference USB Bluetooth arguments",
        args.count("-btlfxboardid") == 1
        and [s for s in args if s.startswith("bt-transport-override=")]
        == ["bt-transport-override=0"],
    )
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oc", type=Path, help="Path to the OC directory in a test copy")
    parser.add_argument("--variant", type=str.upper, choices=("S2", "S3", "S4"), default="S2")
    options = parser.parse_args()
    print(f"{options.variant} reference comparison only. Run ocvalidate separately.")
    try:
        valid = audit(options.oc, options.variant)
    except (
        KeyError,
        AttributeError,
        OSError,
        ValueError,
        TypeError,
        IndexError,
        OverflowError,
        plistlib.InvalidFileException,
        ExpatError,
        RuntimeError,
    ):
        print("[check] Cannot read a required file, path or plist field in the test copy.")
        return 2
    print("Reference fields matched." if valid else "Review differences before a USB test.")
    return 0 if valid else 1


if __name__ == "__main__":
    sys.exit(main())
