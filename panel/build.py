#!/usr/bin/env python3
"""Rebuild the three SP6 P1 driver bundles in a temporary Linux workspace."""
# SPDX-License-Identifier: GPL-2.0-only
# Build orchestration only. Upstream and patched drivers retain their own terms.
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

PANEL = Path(__file__).resolve().parent
D = PANEL / "drivers"
sys.path.insert(0, str(PANEL.parent))
from tools import compiler, inputs
from tools.inputs import digest, require

RECORDS = json.loads((D / "inputs.lock.json").read_text())
TARGETS = json.loads((D / "expected.json").read_text())
VERSIONS = {
    "VoodooInput": ("me.kishorprins.VoodooInput", "1.1.3"),
    "BigSurfaceHIDDriver": ("com.xavier.BigSurfaceHIDDriver", "1.0.0d1"),
    "BigSurface": ("com.xavier.BigSurface", "1.0.6"),
}
DECLARATIONS = """
    // SP6 Tahoe build only. These override existing IOService slots.
    virtual bool willTerminate(IOService *provider, IOOptionBits options) APPLE_KEXT_OVERRIDE;
    virtual bool didTerminate(IOService *provider, IOOptionBits options, bool *defer) APPLE_KEXT_OVERRIDE;
"""
FLAGS = """
-target x86_64-apple-macosx10.12 -std=gnu++14 -mkernel -fapple-kext
-fno-builtin -fno-exceptions -fno-rtti -fno-common -fno-threadsafe-statics
-fno-asynchronous-unwind-tables -fno-unwind-tables -mno-red-zone -mno-mmx
-mno-sse -mno-sse2 -fno-strict-aliasing -fno-omit-frame-pointer -DKERNEL
-DKERNEL_PRIVATE -DDRIVER_PRIVATE -DAPPLE -D__APPLE_API_PRIVATE -D__KERNEL__
-D__DARWIN_UNIX03=1 -nostdinc -isystem MacKernelSDK/Headers -I Dependencies/VirtualSMC
-I Dependencies/LiluSDK/Lilu -I Dependencies -ferror-limit=5 -c -O2
-fstack-protector-strong -fno-use-cxa-atexit -fno-register-global-dtors-with-atexit
-mllvm -disable-atexit-based-global-dtor-lowering -fno-sized-deallocation
-msoft-float -Wno-c99-designator
""".split()
C_ONLY = [x for x in FLAGS if x not in (
    "-std=gnu++14", "-fno-rtti", "-fno-threadsafe-statics", "-fapple-kext"
)]


def prepare(cache, tree):
    """Unpack the pinned sources. Never patch installed headers or existing trees."""
    for name, rec in RECORDS.items():
        path = cache / name
        require(digest(path) == rec["sha256"], name)
        target = tree / rec["target"]
        require(target.resolve().is_relative_to(tree), "Invalid destination")
        with zipfile.ZipFile(path) as z:
            require(z.comment == rec["revision"].encode(), "Wrong git revision")
            require(sum(i.file_size for i in z.infolist()) <= 2 * inputs.MAX_BYTES, name)
            for member in z.infolist():
                if member.is_dir():
                    continue
                rel = Path(*Path(member.filename).parts[1:])
                if name == "p1-lilu.zip" and not rel.as_posix().startswith("Lilu/Headers/"):
                    continue
                if name == "p1-vsmc.zip" and not rel.as_posix().startswith("VirtualSMCSDK/"):
                    continue
                out = target / rel
                require(out.resolve().is_relative_to(target.resolve()), "Invalid member")
                if member.external_attr >> 28 == 10:
                    # No disassembler or instruction decoder is needed here.
                    require(name == "p1-lilu.zip" and rel.name in ("capstone", "hde32.h", "hde64.h"),
                            "Unexpected symlink")
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                with out.open("xb") as f:
                    f.write(z.read(member))
    # A1. Adjust the temporary SDK declaration to use existing IOService slots.
    # No kernel modification and no additional vtable entries.
    header = tree / "MacKernelSDK/Headers/IOKit/hid/IOHIDDevice.h"
    data = header.read_bytes()
    marker = b"virtual void stop( IOService * provider ) APPLE_KEXT_OVERRIDE;"
    require(data.count(marker) == 1 and b"virtual bool didTerminate" not in data,
            "Unexpected IOHIDDevice ABI")
    header.write_bytes(data.replace(marker, marker + b"\n" + DECLARATIONS.encode()))
    patch = D / "P1.patch"
    changed = []
    for line in patch.read_text(encoding="utf-8").splitlines():
        if line.startswith("+++ b/"):
            f = tree / line[6:]
            require(f.resolve().is_relative_to(tree), "Unexpected patch target")
            changed.append(f)
            if f.is_file():
                content = f.read_bytes().replace(b"\r\n", b"\n")
                f.write_bytes(content if content.endswith(b"\n") else content + b"\n")
    require(len(changed) == 12, "Incomplete P1 patch")
    subprocess.run(["patch", "--batch", "--forward", "--fuzz=0", "-p1", "-i", patch],
                   cwd=tree, check=True)
    for f in changed:
        if f.name in ("PanelPower.hpp", "PanelTouch.hpp", "LockKey.hpp"):
            shared = PANEL / "control/common" / f.name
            require(f.read_bytes().strip() == shared.read_bytes().strip(), f.name)
        with f.open("ab") as modified:
            modified.write(b"\n/* Modified by fernrelay on 2026-12-31 for Surface Pro 6 P1. */\n")
    print("P1 driver sources prepared.", flush=True)


def compile_kext(n, tree, usr, ld, jobs):
    root = Path(n) if n == "BigSurface" else Path("Dependencies") / n
    project = (tree / root / (n + ".xcodeproj/project.pbxproj")).read_text()
    def marker(f):
        return f.name + " in Sources */,"
    units = sorted(
        (f.relative_to(tree) for f in (tree / root / n).rglob("*.cpp") if marker(f) in project),
        key=lambda f: project.index(marker(f)),
    )
    require(len(units) >= 3 and len({f.stem for f in units}) == len(units), n)
    bundle, version = VERSIONS[n]
    module = Path(n + "_module.c")
    (tree / module).write_text(
        "#include <mach/mach_types.h>\n#include <mach/kmod.h>\n"
        "extern kern_return_t _start(kmod_info_t *, void *);\n"
        "extern kern_return_t _stop(kmod_info_t *, void *);\n"
        f'__attribute__((visibility("default"))) KMOD_EXPLICIT_DECL({bundle}, "{version}", _start, _stop)\n'
        "__private_extern__ kmod_start_func_t *_realmain = 0;\n"
        "__private_extern__ kmod_stop_func_t *_antimain = 0;\n"
        "__private_extern__ int _kext_apple_cc = 1;\n"
    )
    units.append(module)
    env = dict(os.environ, LD_LIBRARY_PATH=str(usr / "lib/x86_64-linux-gnu"),
               PATH=f"{ld.parent}:{usr}/bin:/usr/bin:/bin", LC_ALL="C")

    def build(f):
        opts = C_ONLY if f.suffix == ".c" else FLAGS
        compiler.run([usr / "bin/clang-20", *opts, "-I", str(root / n), str(f),
                      "-o", f.stem + ".o"], tree, env)

    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        list(pool.map(build, units))
    output = n + ".out"
    compiler.run([ld, "-arch", "x86_64", "-kext", "-macosx_version_min", "10.12",
                  "-no_data_in_code_info", "-no_function_starts", "-Z", "-o", output,
                  *[f.stem + ".o" for f in units], "-L", "MacKernelSDK/Library/universal",
                  "-lkmodc++", "-lkmod"], tree, env)
    return tree / output


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, default=PANEL.parent / "cache")
    ap.add_argument("--out", type=Path, default=PANEL.parent / "out/P1")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("-j", "--jobs", type=int, default=4, choices=range(1, 17))
    a = ap.parse_args()
    cache, out = a.cache.resolve(), a.out.resolve()
    require(a.prepare_only or not (out.exists() or a.out.is_symlink()),
            "Select a new --out directory")
    inputs.LOCK.update(RECORDS)
    needed = list(RECORDS)
    if not a.prepare_only:
        needed += [n for n in inputs.LOCK if n.endswith(".deb")] + ["cctools.zip"]
    inputs.fetch(cache, needed, a.offline)
    with tempfile.TemporaryDirectory(prefix="sp6-p1-") as tmp:
        work = Path(tmp).resolve()
        tree = work / "src"
        prepare(cache, tree)
        if a.prepare_only:
            return
        inputs.unpack(cache, ["cctools.zip"], work / "inputs")
        usr, ld = compiler.toolchain(cache, work / "inputs", work, a.jobs)
        for name, rec in TARGETS.items():
            exe = rec["executable"]
            info = D / "descriptors" / (name + ".plist")
            pl = plistlib.loads(info.read_bytes())
            require(pl["CFBundleExecutable"] == exe and digest(info) == rec["plist"], name)
            binary = compile_kext(exe, tree, usr, ld, a.jobs)
            require(digest(binary) == rec["binary"], f"{exe} differs: {digest(binary)}")
            dest = work / "verified" / (name + ".kext") / "Contents"
            (dest / "MacOS").mkdir(parents=True)
            shutil.copyfile(info, dest / "Info.plist")
            shutil.copyfile(binary, dest / "MacOS" / exe)
            print(f"{name} matched {rec['binary']}", flush=True)
        shutil.copytree(work / "verified", out)
        print("Three verified driver bundles written to", out)


if __name__ == "__main__":
    main()
