"""Exercise the configuration checker with a synthetic tree and no real EFI files."""

# SPDX-License-Identifier: GPL-2.0-only
import contextlib
import hashlib
import io
import plistlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import audit


def main(root):
    kexts = root / "Kexts"
    args = "-btlfxboardid bt-transport-override=0"
    entries = []
    nv = {"boot-args": args}
    cfg = {
        "Kernel": {"Add": entries},
        "NVRAM": {"Add": {audit.APPLE: nv}},
        "PlatformInfo": {"private": "REDACT_ME"},
    }

    def add(name, exe, bid, version):
        bundle = name + ".kext"
        contents = kexts / bundle / "Contents"
        (contents / "MacOS").mkdir(parents=True)
        (contents / "MacOS" / exe).write_bytes(b"synthetic")
        info = plistlib.dumps(
            {"CFBundleExecutable": exe, "CFBundleIdentifier": bid, "CFBundleVersion": version}
        )
        (contents / "Info.plist").write_bytes(info)
        entries.append(
            {
                "BundlePath": bundle,
                "ExecutablePath": "Contents/MacOS/" + exe,
                "PlistPath": "Contents/Info.plist",
                "Enabled": True,
                "Arch": "x86_64",
                "MinKernel": "25.0.0",
                "MaxKernel": "25.99.99",
            }
        )
        return hashlib.sha256(info).hexdigest()

    def run(expected, variant="S2"):
        (root / "config.plist").write_bytes(plistlib.dumps(cfg))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert audit.audit(root, variant) == expected
        assert "REDACT_ME" not in out.getvalue()

    add("Lilu", "Lilu", audit.LILU, "1.7.2")
    meta = add("SP6W2", "AirportMarvell", audit.S2, "1.1.0")
    add("BlueToolFixup", "BlueToolFixup", audit.FIX, "2.7.2")
    exe = hashlib.sha256(b"synthetic").hexdigest()
    with patch.multiple(
        audit,
        INFO_SHA=meta,
        KEXT_SHA=exe,
        BT_SHA=exe,
        S3_INFO_SHA=meta,
        S3_KEXT_SHA=exe,
        S4_INFO_SHA=meta,
        S4_KEXT_SHA=exe,
    ):
        run(True)
        run(False, "S3")
        add("SP6W3", "AirportMarvell", audit.S2, "1.1.0")
        run(False, "S3")
        entries[1]["Enabled"] = False
        run(True, "S3")
        run(False, "S4")
        add("SP6W4", "AirportMarvell", audit.S2, "1.1.0")
        run(False, "S4")
        entries[-2]["Enabled"] = False
        run(True, "S4")
        run(False, "S3")
        run(False, "S2")
        info = kexts / "SP6W4.kext/Contents/Info.plist"
        original = info.read_bytes()
        info.write_bytes(original + b" ")
        run(False, "S4")
        info.write_bytes(original)
        (kexts / "SP6W4.kext/Contents/MacOS/AirportMarvell").write_bytes(b"changed")
        run(False, "S4")
        entries.pop()
        entries[-1]["Enabled"] = True
        run(False)
        (kexts / "SP6W3.kext/Contents/MacOS/AirportMarvell").write_bytes(b"changed")
        run(False, "S3")
        entries.pop()
        entries[1]["Enabled"] = True
        entries.append(entries[1])
        run(False)
        entries.pop()
        entries.reverse()
        run(False)
        entries.reverse()
        nv["boot-args"] += " bt-transport-override=1"
        run(False)
        nv["boot-args"] = args
        add("Other", "Legacy", audit.LEGACY, "1.0")
        run(False)
        entries[-1]["Enabled"] = False
        run(True)
        (kexts / "SP6W2.kext/Contents/MacOS/AirportMarvell").write_bytes(b"changed")
        run(False)
        entries[1]["BundlePath"] = "../"
        try:
            run(False)
        except ValueError:
            pass
        else:
            raise AssertionError("Unexpected path accepted")
    print("20 offline OC comparison cases passed.")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        main(Path(tmp))
