#!/usr/bin/env python3
"""Assemble a clean, reproducible P1 + S4 USB starter kit. Never inspect a real EFI."""
# SPDX-License-Identifier: GPL-3.0-only
import argparse
import contextlib
import hashlib
import json
from pathlib import Path
import plistlib
import tempfile
import urllib.request
import zipfile

PANEL = Path(__file__).resolve().parent
ROOT = PANEL.parent
BASE = PANEL / "template"
LOCK = json.loads((BASE / "releases.lock.json").read_text())
P1 = json.loads((PANEL / "drivers/expected.json").read_text())
PROFILE = "713fc95e52645d6e460daf7d5ebae6006a86b91c7a07f296158721ed2cd84686"
S4 = dict(executable="AirportMarvell",
          binary="2894045ccddb3bcc74a7c3b0d9fb6d2c344aa2c0007d3dbbf6eee120cee607c1",
          plist="2ab2d094d5a6a849483d777567b834df5c6baaf52d24b653e96d2c2610634cd0")
PLUGINS = {
    "Lilu": ("lilu", ""), "VirtualSMC": ("vsmc", "Kexts/"),
    "SMCProcessor": ("vsmc", "Kexts/"), "WhateverGreen": ("weg", ""),
    "NVMeFix": ("nvme", ""), "RestrictEvents": ("restrict", ""),
    "BlueToolFixup": ("bt", ""), "BrightnessKeys": ("brightness", ""),
    "VoodooGPIO": ("surface", "BigSurface/BigSurface.kext/Contents/PlugIns/"),
    "VoodooSerial": ("surface", "BigSurface/BigSurface.kext/Contents/PlugIns/"),
}
NOTICE = ("Lilu", "OpenCorePkg", "OpenHfsPlus", "RestrictEvents", "VirtualSMC", "WhateverGreen",
          "NVMeFix", "BrightnessKeys", "VoodooInput", "BlueToolFixup")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(value, what):
    if not value:
        raise ValueError(what)


def acquire(cache, offline, stack):
    archives = {}
    for key, rec in LOCK.items():
        url, pin = rec["url"], rec["sha256"]
        require(url.startswith("https://github.com/") and "/releases/download/" in url, key)
        path = cache / url.split("/")[-1]
        require(not path.is_symlink(), "Unexpected link")
        if not path.exists():
            require(not offline, "Supply pinned file " + path.name)
            print("Downloading", path.name, flush=True)
            with urllib.request.urlopen(url, timeout=90) as r:
                require(r.geturl().startswith("https://"), "Insecure redirect")
                data = r.read(64 * 1024**2)
            require(sha(data) == pin, f"Unexpected release bytes: {key}")
            cache.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as f:
                f.write(data)
        require(sha(path.read_bytes()) == pin, f"Wrong release archive: {key}")
        archives[key] = stack.enter_context(zipfile.ZipFile(path))
    return archives


def assemble(archives, drivers, wifi):
    oc = archives["opencore"]
    files = {}
    profile = (BASE / "config.plist").read_bytes()
    require(sha(profile) == PROFILE, "Only the unpersonalized public profile can be packaged")
    files["EFI/OC/config.plist"] = profile
    # Exclude the bootloader's own fallback entry from its picker.
    files["EFI/BOOT/.contentVisibility"] = b"Disabled"
    for path in ("BOOT/BOOTx64.efi", "OC/OpenCore.efi", "OC/Drivers/OpenRuntime.efi",
                 "OC/Drivers/OpenHfsPlus.efi"):
        files["EFI/" + path] = oc.read("X64/EFI/" + path)
    for name in ("EC-USBX", "PLUG", "PNLF"):
        f = f"SSDT-{name}.aml"
        files["EFI/OC/ACPI/" + f] = oc.read("Docs/AcpiSamples/Binaries/" + f)
    files["EFI/OC/ACPI/SSDT-SURFACE.aml"] = archives["surface"].read("BigSurface/SSDT-SURFACE.aml")
    base = "EFI/OC/Kexts/"
    for name, (key, prefix) in PLUGINS.items():
        z = archives[key]
        folder = name + ".kext/Contents/"
        for path in ("Info.plist", "MacOS/" + name, "_CodeSignature/CodeResources"):
            src = prefix + folder + path
            if path.startswith("_") and src not in z.namelist():
                continue
            files[base + folder + path] = z.read(src)
    for name, rec in {**P1, "SP6W4": S4}.items():
        directory = wifi if name == "SP6W4" else drivers
        bundle = name + ".kext/Contents/"
        for rel, field in (("Info.plist", "plist"), ("MacOS/" + rec["executable"], "binary")):
            data = (directory / bundle / rel).read_bytes()
            require(sha(data) == rec[field], name + " digest mismatch")
            files[base + bundle + rel] = data
    files[base + "SP6Ports.kext/Contents/Info.plist"] = (BASE / "SP6Ports.plist").read_bytes()
    config = plistlib.loads(profile)
    seen = set()
    for item in config["Kernel"]["Add"]:
        folder = base + item["BundlePath"] + "/"
        info = plistlib.loads(files[folder + item["PlistPath"]])
        bid = info["CFBundleIdentifier"]
        require(item["Enabled"] and bid not in seen, "Disabled or duplicate driver")
        seen.add(bid)
        if item["ExecutablePath"]:
            path = item["ExecutablePath"]
            require(Path(path).name == info["CFBundleExecutable"] and
                    len(files[folder + path]) > 4096, "Invalid executable")
        else:
            require(bid == "io.fernrelay.SP6Ports", bid)
    require(len(seen) == 15, "Incomplete driver set")
    for n in ("macserial", "ocvalidate"):
        for suffix in ("", ".exe", ".linux"):
            files["Tools/" + n + suffix] = oc.read(f"Utilities/{n}/{n}{suffix}")
        files["Tools/" + n + ".md"] = oc.read(f"Utilities/{n}/README.md")
    for n in ("Prepare-Windows.cmd", "Prepare.command", "Prepare.ps1", "START-HERE.txt", "TouchCheck.html"):
        content = (PANEL / "setup" / n).read_bytes().replace(b"\r\n", b"\n")
        files[n] = content.replace(b"\n", b"\r\n") if n.endswith((".cmd", ".ps1")) else content
    for n in NOTICE:
        files["Licenses/" + n + ".txt"] = (PANEL / "licenses" / (n + ".txt")).read_bytes()
    files["Licenses/GPL-3.0.txt"] = (PANEL / "LICENSE").read_bytes()
    files["Licenses/GPL-2.0.txt"] = (ROOT / "LICENSE").read_bytes()
    files["Licenses/AirportMarvell.md"] = (ROOT / "notices/AirportMarvell.md").read_bytes()
    files["Licenses/itlwm-LICENSE.txt"] = (ROOT / "notices/itlwm-LICENSE.txt").read_bytes()
    files["Licenses/Marvell-Firmware-LICENCE"] = (PANEL / "licenses/Marvell-Firmware-LICENCE").read_bytes()
    files["Licenses/P1.md"] = (PANEL / "NOTICES.md").read_bytes()
    files["Licenses/upstream.json"] = (BASE / "releases.lock.json").read_bytes()
    files["SHA256SUMS.before-setup"] = "".join(
        f"{sha(files[name])}  {name}\n" for name in sorted(files)
    ).encode()
    return files


def write_zip(path, files):
    path.parent.mkdir(parents=True, exist_ok=True)
    require(not (path.exists() or path.is_symlink()), "Choose a new --out path")
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        zpath = Path(tmp) / "kit.zip"
        with zipfile.ZipFile(zpath, "x") as z:
            for name, data in sorted(files.items()):
                require(data and not name.startswith("/") and ".." not in name.split("/"), name)
                info = zipfile.ZipInfo(name, (2026, 12, 31, 0, 0, 0))
                info.create_system = 3
                binary = (name.endswith((".efi", ".command")) or "/MacOS/" in name or
                          (name.startswith("Tools/") and not name.endswith(".md")))
                info.external_attr = (0o100755 if binary else 0o100644) << 16
                z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        with zipfile.ZipFile(zpath) as z:
            require(len(z.namelist()) == len(files) and z.testzip() is None, "ZIP error")
        with path.open("xb") as f:
            f.write(zpath.read_bytes())
    print(f"{sha(path.read_bytes())}  {path.name}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, default=ROOT / "cache")
    ap.add_argument("--drivers", type=Path, default=ROOT / "out/P1")
    ap.add_argument("--wifi", type=Path, default=ROOT / "out/S4")
    ap.add_argument("--out", type=Path, default=ROOT / "out/SurfacePro6-EFI-P1-S4.zip")
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    with contextlib.ExitStack() as stack:
        archives = acquire(args.cache, args.offline, stack)
        write_zip(args.out, assemble(archives, args.drivers, args.wifi))


if __name__ == "__main__":
    main()
