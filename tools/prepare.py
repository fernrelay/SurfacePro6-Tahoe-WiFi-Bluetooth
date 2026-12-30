"""Reconstruct the Tahoe overlay exactly where AirportMarvell expects it."""

# SPDX-License-Identifier: GPL-2.0-only
import plistlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

from tools.inputs import ROOT, digest, require

PATCH = ROOT / "patches" / "S2.patch"
PATCH_SHA = "b95ecd19f94f9819dd9bcf5621b69b86cc07be1f40a9ada878a51ab0bea38665"
INFO_SHA = "a9d9e5888f97556f0551dbbaf962647237b1011a9ae9163937e2053197d96e2d"
KEXT_SHA = "1fc4dbf6e74263d5f5ef9be23d78cbdd51737dccbfa4157a28f8738396f37fff"
FW_SHA = "749524a74f33fb2b0cb96ca53996c3222ceb3ba5268d2ab383df5c90fb14d808"
BUILD = "_SP6-S2-70fba6352"
S3_PATCH = ROOT / "patches" / "S3.patch"
S3_PATCH_SHA = "d7a2a24d1e3d6f35634378148e2125824c5308e951fe2d2d0720c57524433f5d"
S3_INFO_SHA = "d81778021c4310d244be6e37530ef73f607b816c2825e174b12052cd511d9229"
S3_KEXT_SHA = "5e652060479d3877f3cdb56874b307e98b5f5ed13633d2d535f65b88fa4495eb"
S3_BUILD = "_SP6-S3-70fba6352"

S4_PATCH = ROOT / "patches" / "S4.patch"
S4_PATCH_SHA = "45af8adbbdeac85e8b8421c3b45b5a90bf9542f0f5f72d5d3f330c0bdddab758"
S4_INFO_SHA = "2ab2d094d5a6a849483d777567b834df5c6baaf52d24b653e96d2c2610634cd0"
S4_KEXT_SHA = "2894045ccddb3bcc74a7c3b0d9fb6d2c344aa2c0007d3dbbf6eee120cee607c1"
S4_BUILD = "_SP6-S4-70fba6352"

MODULE = """#include <mach/mach_types.h>
#include <mach/kmod.h>
extern kern_return_t _start(kmod_info_t *, void *);
extern kern_return_t _stop(kmod_info_t *, void *);
__attribute__((visibility("default"))) KMOD_EXPLICIT_DECL(com.xiufeng-dev.AirportMarvell, "1.1.0", _start, _stop)
__attribute__((visibility("default"))) kmod_start_func_t *_realmain = 0;
__attribute__((visibility("default"))) kmod_stop_func_t *_antimain = 0;
__private_extern__ int _kext_apple_cc = 1;
"""


def prepare(inputs, tree, variant="S2"):
    require(variant in ("S2", "S3", "S4"), "Unsupported variant")
    tree.mkdir()
    upstream = inputs / "tahoe"
    kext = upstream / "kext/Marvell8897AirportNative"
    for sub in ("Headers", "Library"):
        shutil.copytree(inputs / "sdk" / sub, tree / "MacKernelSDK" / sub)
    subprocess.run(
        [sys.executable, upstream / "tools/import_shared.py", inputs / "itl", tree], check=True
    )
    shutil.copytree(kext / "overlay", tree, dirs_exist_ok=True)
    shutil.copytree(kext / "hal_mw8897", tree / "include/HAL", dirs_exist_ok=True)
    fw = upstream / "firmware/pcie8897_uapsta.bin"
    require(digest(fw) == FW_SHA, "Unexpected Marvell firmware")
    subprocess.run(
        [
            sys.executable,
            upstream / "tools/generate_fw_image.py",
            fw,
            tree / "include/HAL/FwImage.cpp",
        ],
        check=True,
    )
    require(digest(PATCH) == PATCH_SHA, "Check your S2 patch before rebuilding")
    with PATCH.open("rb") as patch:
        result = subprocess.run(
            ["patch", "--batch", "--forward", "--fuzz=0", "-p1"],
            check=False,
            cwd=tree,
            stdin=patch,
            stdout=subprocess.PIPE,
            text=True,
        )
    if (
        result.returncode
        or "offset" in result.stdout
        or result.stdout.count("patching file ") != 11
    ):
        raise ValueError("S2 patch did not apply exactly\n" + result.stdout)
    # Leave the original notices and line numbers intact in every modified source file.
    for line in result.stdout.splitlines():
        if line.startswith("patching file "):
            target = (tree / line.removeprefix("patching file ")).resolve(strict=True)
            require(target.is_relative_to(tree), "Unexpected patch target")
            with target.open("ab") as f:
                f.write(
                    b"\n/* Modified by fernrelay on 2026-12-30 for the Surface Pro 6 S2 port. */\n"
                )
    (tree / "module.c").write_text(MODULE)
    print("Applied the S2 changes to 11 files without fuzz or offsets", flush=True)
    for label, path, expected, count in [
        ("S3", S3_PATCH, S3_PATCH_SHA, 12),
        ("S4", S4_PATCH, S4_PATCH_SHA, 6),
    ]:
        if variant == "S2":
            break
        require(digest(path) == expected, f"Check your {label} patch before rebuilding")
        with path.open("rb") as patch:
            result = subprocess.run(
                ["patch", "--batch", "--forward", "--fuzz=0", "-p1"],
                check=False,
                cwd=tree,
                stdin=patch,
                stdout=subprocess.PIPE,
                text=True,
            )
        require(
            result.returncode == 0
            and "offset" not in result.stdout
            and result.stdout.count("patching file ") == count,
            f"{label} patch did not apply exactly\n" + result.stdout,
        )
        print(f"Applied {label} to {count} files without fuzz or offsets", flush=True)
        if label == variant:
            break


def translation_units(tree):
    """Use the order in the pinned Xcode target, including sources built as C++."""
    project = (tree / "AirportMarvell.xcodeproj/project.pbxproj").read_text()
    files = dict(re.findall(r'(\w{24}) = \{isa = PBXFileReference; path = "([^"]+)"', project))
    keys = dict(re.findall(r"(\w{24}) = \{isa = PBXBuildFile; fileRef = (\w{24});", project))
    group = project.split("2066348F3AF74951476AA36D = {isa = PBXSourcesBuildPhase;")[1].split(");")[
        0
    ]
    names = [files[keys[k]] for k in re.findall(r"(\w{24}),", group)]
    require(
        len(names) == 77 and len({Path(x).stem for x in names}) == 77, "Unexpected target layout"
    )
    for x in names:
        require((tree / x).is_file() and (tree / x).resolve().is_relative_to(tree), x)
    return names + ["module.c"]


def metadata(tree, variant="S2"):
    """Expand upstream's template and reproduce the dependency order of the S2 test."""
    fields = {
        "DEVELOPMENT_LANGUAGE": "en",
        "EXECUTABLE_NAME": "AirportMarvell",
        "PRODUCT_BUNDLE_IDENTIFIER": "com.xiufeng-dev.AirportMarvell",
        "PRODUCT_NAME": "AirportMarvell",
        "PRODUCT_BUNDLE_PACKAGE_TYPE": "KEXT",
        "MODULE_VERSION": "1.1.0",
        "AIRPORTMARVELL_BUILD": BUILD,
    }
    raw = (tree / "AirportMarvell/AirportMarvell-Tahoe-Info.plist").read_text()
    for key, value in fields.items():
        raw = raw.replace("$(" + key + ")", value)
    require("$(" not in raw, "Unexpected Xcode variable")
    info = plistlib.loads(raw.encode())
    info.update(
        CFBundleSupportedPlatforms=["MacOSX"],
        LSMinimumSystemVersion="10.15",
        SP6Trial="Tahoe 25G450 S2",
    )
    info = plistlib.loads(plistlib.dumps(info))
    info["OSBundleLibraries"]["com.apple.driver.AppleACPIPlatform"] = "6.1"
    if variant == "S3":
        info.update(AirportMarvellBuild=S3_BUILD, SP6Trial="Tahoe 25G450 S3 USB trial")
    if variant == "S4":
        info.update(AirportMarvellBuild=S4_BUILD, SP6Trial="Tahoe 25G450 S4 USB trial")
    return plistlib.dumps(info, sort_keys=False)
