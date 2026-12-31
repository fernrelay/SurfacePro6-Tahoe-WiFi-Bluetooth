#!/usr/bin/env python3
"""Read-only ZIP audit. Optional setup tests execute the local checkout scripts in scratch space."""
# SPDX-License-Identifier: GPL-3.0-only
import argparse
import copy
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

from package import PANEL, PROFILE, P1, S4, sha, require

sys.path.insert(0, str(PANEL.parent))
from tools.audit import audit


def verify(path, dest):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        require(len(names) == len(set(x.lower() for x in names)), "Duplicate name")
        require(sum(i.file_size for i in z.infolist()) < 32 * 1024**2, "Unexpected size")
        require(z.testzip() is None, "Bad CRC")
        for item in z.infolist():
            name = item.filename
            target = dest / name
            require("\\" not in name and ":" not in name and ".." not in name.split("/")
                    and not Path(name).is_absolute() and target.resolve().is_relative_to(dest)
                    and item.external_attr >> 28 == 8, "Unsafe member")
            target.parent.mkdir(exist_ok=True, parents=True)
            with target.open("xb") as f:
                f.write(z.read(item))
            target.chmod((item.external_attr >> 16) & 0o755)
        resources = z.read("SHA256SUMS.before-setup").decode().splitlines()
        require({row[66:] for row in resources} == set(names) - {"SHA256SUMS.before-setup"},
                "Manifest incomplete")
        require(all(sha(z.read(row[66:])) == row[:64] for row in resources), "File changed")
    oc = dest / "EFI/OC"
    raw = (oc / "config.plist").read_bytes()
    require(sha(raw) == PROFILE, "Expected exact neutral template")
    c = plistlib.loads(raw)
    require(not c["Misc"]["Tools"] and not c["Misc"]["Entries"], "Unexpected boot tool")
    require((dest / "EFI/BOOT/.contentVisibility").read_bytes() == b"Disabled", "Self entry")
    expected = {"BOOT/BOOTx64.efi", "BOOT/.contentVisibility", "OC/OpenCore.efi", "OC/config.plist"}
    for group, key, folder in (("ACPI", "Add", "ACPI"), ("UEFI", "Drivers", "Drivers")):
        for e in c[group][key]:
            require(e["Enabled"], e["Path"])
            expected.add(f"OC/{folder}/" + e["Path"])
    ids = set()
    for item in c["Kernel"]["Add"]:
        name = item["BundlePath"]
        prefix = "OC/Kexts/" + name + "/"
        pkg = dest / "EFI" / prefix
        info = (pkg / item["PlistPath"]).read_bytes()
        pl = plistlib.loads(info)
        ident = pl["CFBundleIdentifier"]
        require(item["Enabled"] and ident not in ids, "Duplicate or inactive driver")
        ids.add(ident)
        expected.add(prefix + item["PlistPath"])
        if item["ExecutablePath"]:
            binary = (pkg / item["ExecutablePath"]).read_bytes()
            require(Path(item["ExecutablePath"]).name == pl["CFBundleExecutable"], name)
            expected.add(prefix + item["ExecutablePath"])
            proof = {**P1, "SP6W4": S4}.get(name[:-5])
            if proof:
                require(sha(binary) == proof["binary"] and sha(info) == proof["plist"], name)
        if name in ("VoodooGPIO.kext", "VoodooSerial.kext"):
            expected.add(prefix + "Contents/_CodeSignature/CodeResources")
    actual = {n[4:] for n in names if n.startswith("EFI/")}
    require(len(ids) == 15 and actual == expected, "EFI member mismatch")
    require(audit(oc, "S4"), "Wireless check")
    for filename in ("Prepare.ps1", "Prepare-Windows.cmd", "Prepare.command", "TouchCheck.html", "START-HERE.txt"):
        require((dest / filename).read_bytes().replace(b"\r\n", b"\n") ==
                (PANEL / "setup" / filename).read_bytes().replace(b"\r\n", b"\n"), filename)
    print("Manifest, placeholder identity, boot files, 15 drivers and S4 paths passed.")
    return c


def setup(trial, baseline, target):
    # Run only on a kit from a trusted local build. Setup verifies helper SHAs before execution.
    windows = os.name == "nt"
    prepared = target / "EFI/OC/config.plist"
    old = target / "MyConfig.plist"
    original = trial / "EFI/OC/config.plist"
    start = (["powershell.exe", "-NoProfile", "-NonInteractive", "-File", "Prepare.ps1"]
             if windows else ["bash", "Prepare.command"])
    def run(ok):
        proc = subprocess.run(start, cwd=target, capture_output=True, timeout=35)
        require((proc.returncode == 0) == ok and (b"READY" in proc.stdout) == ok,
                "Unexpected local setup result")

    shutil.copytree(trial, target)
    run(True)
    raw = prepared.read_bytes()
    current = plistlib.loads(raw)
    g = current["PlatformInfo"]["Generic"]
    default = baseline["PlatformInfo"]["Generic"]
    update = copy.deepcopy(baseline)
    keys = ["SystemSerialNumber", "SystemUUID", "MLB", "ROM"]
    for field in keys:
        require(g[field] != default[field], "Unfilled field")
        update["PlatformInfo"]["Generic"][field] = g[field]
    require(current == update and len(g["ROM"]) == 6 and g["ROM"][0] == 2, "Invalid generation")
    run(False)
    require(raw == prepared.read_bytes(), "Unexpected repeat write")
    old.write_bytes(raw)
    shutil.copyfile(original, prepared)
    run(True)
    require(plistlib.loads(prepared.read_bytes()) == current and old.read_bytes() == raw,
            "Import changed original")
    shutil.copyfile(original, prepared)
    for bad in (b"not a plist", original.read_bytes(),
                raw.replace(b"MacBookPro16,2", b"MacBookPro16,3"),
                raw.replace(g["MLB"].encode(), b"bad-mlb")):
        old.write_bytes(bad)
        run(False)
        require(sha(prepared.read_bytes()) == PROFILE, "Touched template on failure")
    old.unlink()
    ext = ".exe" if windows else ("" if sys.platform == "darwin" else ".linux")
    helper = target / ("Tools/macserial" + ext)
    helper.write_bytes(b"invalid")
    run(False)
    require(sha(prepared.read_bytes()) == PROFILE, "Touched template on hash mismatch")
    print("Setup passed: create, repeat refusal, import, four invalid imports, damaged tool.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("kit", type=Path)
    ap.add_argument("--exercise-setup", action="store_true",
                    help="Run the included setup on scratch copies of a trusted local build")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="SP6 kit ") as d:
        work = Path(d).resolve()
        trial = work / "unpacked"
        cfg = verify(a.kit, trial)
        if a.exercise_setup:
            setup(trial, cfg, work / "new copy")


if __name__ == "__main__":
    main()
