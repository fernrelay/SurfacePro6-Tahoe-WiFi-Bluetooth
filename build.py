#!/usr/bin/env python3
"""Reproduce the Surface Pro 6 AirportMarvell S2 kext. Never installs or edits an EFI."""

# SPDX-License-Identifier: GPL-2.0-only
import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from tools.compiler import compile_s2, toolchain
from tools.inputs import LOCK, ROOT, SOURCE, digest, fetch, require, unpack
from tools.prepare import INFO_SHA, metadata, prepare, translation_units


def export(out, executable, info, inputs):
    out.mkdir(parents=True, exist_ok=True)
    final = out / "S2"
    if final.exists():
        raise ValueError("S2 output exists. Use --out with a different directory.")
    with tempfile.TemporaryDirectory(dir=out) as staging:
        pkg = Path(staging) / "S2"
        content = pkg / "SP6W2.kext/Contents"
        (content / "MacOS").mkdir(parents=True)
        (content / "Info.plist").write_bytes(info)
        binary = content / "MacOS/AirportMarvell"
        shutil.copyfile(executable, binary)
        binary.chmod(0o755)
        for f in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
            shutil.copyfile(inputs / "tahoe" / f, pkg / f)
        files = [p for p in sorted(pkg.rglob("*")) if p.is_file()]
        (pkg / "SHA256SUMS").write_text(
            "".join(f"{digest(p)}  {p.relative_to(pkg)}\n" for p in files)
        )
        require(
            digest(binary) == digest(executable) and digest(content / "Info.plist") == INFO_SHA,
            "Output read-back failed",
        )
        pkg.rename(final)
    print(f"Created {final}. No EFI or system files were changed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("fetch", "test", "build"))
    parser.add_argument("--offline", action="store_true", help="Reject missing cached files")
    parser.add_argument("--cache", type=Path, default=ROOT / "cache")
    parser.add_argument("--out", type=Path, default=ROOT / "out")
    parser.add_argument("-j", "--jobs", type=int, choices=range(1, 17), default=4, metavar="1..16")
    opt = parser.parse_args()
    require(sys.version_info >= (3, 11) and __debug__, "Use Python 3.11+ without optimization")
    require(
        platform.system() == "Linux" and platform.machine() == "x86_64",
        "Use a Linux x86_64 build host (tested on Ubuntu 24.04)",
    )
    os.environ["LC_ALL"] = "C"
    cache = opt.cache.resolve()
    out = opt.out.resolve()
    if opt.action == "build":
        require(not (out / "S2").exists(), "Output already exists. Pick a different --out.")
    names = SOURCE if opt.action == "test" else tuple(LOCK)
    fetch(cache, names, opt.offline)
    if opt.action == "fetch":
        return
    with tempfile.TemporaryDirectory(prefix="sp6-s2-") as td:
        work = Path(td).resolve()
        inputs = work / "upstream"
        tree = work / "work"
        unpack(cache, [name for name in names if name.endswith(".zip")], inputs)
        prepare(inputs, tree)
        translation_units(tree)
        info = metadata(tree)
        require(hashlib.sha256(info).hexdigest() == INFO_SHA, "Metadata mismatch")
        for name in ("requests", "beacons", "interfaces"):
            subprocess.run([sys.executable, ROOT / "tests" / (name + ".py"), tree], check=True)
        for name in ("audit", "check"):
            subprocess.run([sys.executable, ROOT / "tests" / (name + ".py")], check=True)
        if opt.action == "build":
            usr, ld = toolchain(cache, inputs, work, opt.jobs)
            executable = compile_s2(tree, usr, ld, opt.jobs)
            export(out, executable, info, inputs)


if __name__ == "__main__":
    main()
