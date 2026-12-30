#!/usr/bin/env python3
"""Build the Surface Pro 6 AirportMarvell S2, S3 or S4 kext. Never installs or edits an EFI."""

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

from tools.compiler import compile_driver, toolchain
from tools.inputs import LOCK, ROOT, SOURCE, digest, fetch, require, unpack
from tools.prepare import INFO_SHA, S3_INFO_SHA, S4_INFO_SHA, metadata, prepare, translation_units


def export(out, executable, info, inputs, variant, info_sha):
    out.mkdir(parents=True, exist_ok=True)
    final = out / variant
    if final.exists():
        raise ValueError(f"{variant} output exists. Use --out with a different directory.")
    with tempfile.TemporaryDirectory(dir=out) as staging:
        pkg = Path(staging) / variant
        bundle = f"SP6W{variant[-1]}.kext"
        content = pkg / bundle / "Contents"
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
            digest(binary) == digest(executable) and digest(content / "Info.plist") == info_sha,
            "Output read-back failed",
        )
        pkg.rename(final)
    print(f"Created {final}. No EFI or system files were changed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("fetch", "test", "build"))
    parser.add_argument(
        "--variant",
        type=str.upper,
        choices=("S2", "S3", "S4"),
        default="S2",
        help="S2 by default. S3 and S4 are separate USB trials.",
    )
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
        require(not (out / opt.variant).exists(), "Output already exists. Pick a different --out.")
    names = SOURCE if opt.action == "test" else tuple(LOCK)
    fetch(cache, names, opt.offline)
    if opt.action == "fetch":
        return
    with tempfile.TemporaryDirectory(prefix="sp6-wifi-") as td:
        work = Path(td).resolve()
        inputs = work / "upstream"
        tree = work / "work"
        unpack(cache, [name for name in names if name.endswith(".zip")], inputs)
        prepare(inputs, tree, opt.variant)
        translation_units(tree)
        info = metadata(tree, opt.variant)
        info_sha = {"S2": INFO_SHA, "S3": S3_INFO_SHA, "S4": S4_INFO_SHA}[opt.variant]
        require(hashlib.sha256(info).hexdigest() == info_sha, "Metadata mismatch")
        tests = ["requests", "beacons", "interfaces"]
        if opt.variant in ("S3", "S4"):
            tests.append("stability")
        if opt.variant == "S4":
            tests.append("renewal")
        for name in tests:
            subprocess.run([sys.executable, ROOT / "tests" / (name + ".py"), tree], check=True)
        for name in ("audit", "check"):
            subprocess.run([sys.executable, ROOT / "tests" / (name + ".py")], check=True)
        if opt.action == "build":
            usr, ld = toolchain(cache, inputs, work, opt.jobs)
            executable = compile_driver(tree, usr, ld, opt.jobs, opt.variant)
            export(out, executable, info, inputs, opt.variant, info_sha)


if __name__ == "__main__":
    main()
