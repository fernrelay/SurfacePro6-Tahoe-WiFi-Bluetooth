"""Build the Apple-targeting linker and the SP6 driver in a disposable directory."""

# SPDX-License-Identifier: GPL-2.0-only
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.inputs import LOCK, digest, require
from tools.prepare import (
    BUILD,
    KEXT_SHA,
    S3_BUILD,
    S3_KEXT_SHA,
    S4_BUILD,
    S4_KEXT_SHA,
    translation_units,
)

TARGET = "x86_64-apple-darwin"
CFLAGS = [
    "-target",
    "x86_64-apple-macosx10.15",
    "-mkernel",
    "-fno-builtin",
    "-fno-common",
    "-fno-asynchronous-unwind-tables",
    "-fno-unwind-tables",
    "-mno-red-zone",
    "-mno-mmx",
    "-mno-sse",
    "-mno-sse2",
    "-fno-strict-aliasing",
    "-fno-omit-frame-pointer",
    "-DKERNEL",
    "-DKERNEL_PRIVATE",
    "-DDRIVER_PRIVATE",
    "-DAPPLE",
    "-D__APPLE_API_PRIVATE",
    "-D__KERNEL__",
    "-D__DARWIN_UNIX03=1",
    "-nostdinc",
    "-ferror-limit=4",
    "-O2",
    "-fstack-protector-strong",
    "-msoft-float",
    "-c",
]
CXXFLAGS = [
    "-x",
    "c++",
    "-std=gnu++17",
    "-fapple-kext",
    "-fno-exceptions",
    "-fno-rtti",
    "-fno-threadsafe-statics",
    "-fno-use-cxa-atexit",
    "-fno-register-global-dtors-with-atexit",
    "-mllvm",
    "-disable-atexit-based-global-dtor-lowering",
    "-fno-sized-deallocation",
    "-Wno-c99-designator",
    "-Wno-deprecated-register",
    "-Wno-register",
    "-Wno-deprecated-declarations",
    "-DIEEE80211_STA_ONLY",
    "-D__IO80211_TARGET=__MAC_26_0",
    "-DIO80211FAMILY_V2",
    "-DAIRPORT_WCL",
    "-DAIRPORT_VTD",
    "-DUSE_APPLE_SUPPLICANT",
    "-DAIRPORT",
    "-D__PRIVATE_SPI__",
    "-include",
    "AirportMarvell/PrivateSPI.pch",
]
CXXFLAGS += [
    '-DITLWM_VERSION="1.1.0"',
    '-DGIT_COMMIT="70fba6352"',
    f'-DAIRPORTMARVELL_BUILD="{BUILD}"',
]
for inc in (
    "include/Airport",
    "include/HAL",
    "itl80211/linux",
    "itl80211/openbsd/sys",
    "itl80211/openbsd/crypto",
    "itl80211/openbsd/net80211",
    "AirportMarvell",
):
    CXXFLAGS += ["-iquote", inc]
for inc in ("itl80211/openbsd", "itl80211", "include"):
    CXXFLAGS += ["-isystem", inc]
CXXFLAGS += ["-Wsystem-headers", "-Werror=return-type"]


def run(args, work, env, timeout=600):
    result = subprocess.run(
        args,
        check=False,
        cwd=work,
        env=env,
        timeout=timeout,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if result.returncode:
        lines = [x for x in result.stdout.splitlines() if "error:" in x]
        details = "\n".join(lines[:12]) or result.stdout[-3000:]
        raise RuntimeError(f"{args[0]} failed in {work.name}\n{details}")


def toolchain(cache, inputs, work, jobs):
    print("Building cctools-port in temporary storage", flush=True)
    toolchain = work / "toolchain"
    for name, record in LOCK.items():
        if name.endswith(".deb"):
            require(digest(cache / name) == record["sha256"], f"Changed package: {name}")
            subprocess.run(["dpkg-deb", "-x", cache / name, toolchain], check=True)
    usr = toolchain / "usr"
    libs = usr / "lib/x86_64-linux-gnu"
    env = dict(
        os.environ,
        PATH=f"{usr}/lib/llvm-20/bin:{usr}/bin:/usr/bin:/bin",
        LC_ALL="C",
        LD_LIBRARY_PATH=str(libs),
        CC="clang",
        CXX="clang++",
        CFLAGS="-O2 -Wno-error=implicit-function-declaration",
        CXXFLAGS="-O2 -fdelayed-template-parsing -Wno-error -Wno-deprecated-declarations",
        LDFLAGS=f"-L{libs}",
        CPPFLAGS=f"-I{usr}/include",
    )
    cctools = inputs / "cctools/cctools"
    prefix = work / "linker"
    run(
        [
            "./configure",
            f"--target={TARGET}",
            f"--prefix={prefix}",
            "--disable-lto-support",
            "--disable-tapi-support",
            "--disable-clang-as",
        ],
        cctools,
        env,
    )
    run(["make", f"-j{jobs}"], cctools, env)
    run(["make", "install"], cctools, env)
    ld = prefix / "bin" / (TARGET + "-ld")
    require(ld.is_file(), "Missing Mach-O linker")
    return usr, ld


def compile_driver(tree, usr, ld, jobs, variant):
    require(variant in ("S2", "S3", "S4"), "Unknown driver variant")
    marker = {"S2": BUILD, "S3": S3_BUILD, "S4": S4_BUILD}[variant]
    flags_cpp = [flag.replace(BUILD, marker) for flag in CXXFLAGS]
    units = translation_units(tree)
    tc = usr / "bin"
    env = dict(
        os.environ,
        LD_LIBRARY_PATH=str(usr / "lib/x86_64-linux-gnu"),
        PATH=f"{ld.parent}:{tc}:/usr/bin:/bin",
        LC_ALL="C",
    )

    def compile_one(name):
        obj = Path(name).stem + ".o"
        flags = [] if name == "module.c" else flags_cpp
        run(
            [
                tc / "clang-20",
                *CFLAGS,
                *flags,
                "-isystem",
                "MacKernelSDK/Headers",
                name,
                "-o",
                obj,
            ],
            tree,
            env,
            180,
        )
        return obj

    print("Compiling 77 driver sources and the module entry point", flush=True)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        objects = list(pool.map(compile_one, units))
    run(
        [
            ld,
            "-arch",
            "x86_64",
            "-kext",
            "-macosx_version_min",
            "10.15",
            "-no_data_in_code_info",
            "-no_function_starts",
            "-Z",
            "-o",
            "AirportMarvell.bin",
            *objects,
            "-L",
            "MacKernelSDK/Library/universal",
            "-lkmodc++",
            "-lkmod",
            "-exported_symbols_list",
            "AirportMarvell/Kext.exports",
        ],
        tree,
        env,
    )
    path = tree / "AirportMarvell.bin"
    got = digest(path)
    expected = {"S2": KEXT_SHA, "S3": S3_KEXT_SHA, "S4": S4_KEXT_SHA}[variant]
    require(got == expected, f"Executable differs from the {variant} reference: {got}")
    print(f"Verified {variant} executable  {got}", flush=True)
    return path
