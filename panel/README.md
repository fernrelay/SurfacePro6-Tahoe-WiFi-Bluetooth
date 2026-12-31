# P1 developer guide / P1 开发与构建

[中文安装步骤](../docs/P1.zh-CN.md) · [User guide](../docs/P1.md) · [Download binaries and corresponding source](https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth/releases/tag/p1) · [Notices](NOTICES.md)

Run the commands below from the **root of a clean checkout** at tag `p1`. The public build takes no input from an existing boot disk. The ZIP packager refuses a personalized template. Never submit your prepared configuration to Git.

下列命令在 `p1` 标签的仓库根目录运行。普通用户直接使用发布附件即可。工具只从固定的源代码、模板和上游档案构建。它不会读取内置引导、自动挂载分区或安装到系统盘。不要提交已生成的身份信息。

## Build the boot kit / 生成公开版引导包

Use Ubuntu 24.04 x86-64 (WSL 2 works), Python 3.11+, GNU patch and the [wireless build prerequisites](../README.md#optional-wireless-only-s4-build). Work in an empty output directory. Fetching verifies SHA-256 pins. `--offline` requires an existing verified cache. The scripts stop on a missing input, mismatched build or existing output.

```bash
sudo apt update
sudo apt install -y git build-essential python3 patch ca-certificates libllvm20 libxml2-dev zlib1g-dev libssl-dev liblzma-dev
python3 build.py build --variant s4 -j 4
python3 panel/build.py -j 4
python3 panel/package.py
python3 panel/test_kit.py out/SurfacePro6-EFI-P1-S4.zip
```

On a kit you built and trust, `python3 panel/test_kit.py out/SurfacePro6-EFI-P1-S4.zip --exercise-setup` also tests the included setup on temporary copies. It runs local version-pinned tools and checks generation, exact four-field import, refusal on a repeat run, invalid profiles and a damaged utility. It needs no EFI partition. After extracting, use OpenCore 1.0.8 `ocvalidate` to check the profile and `python3 tools/audit.py --variant s4 /path/to/EFI/OC` to compare wireless entries. USB mapping requires hardware tests.

- [P1.patch](drivers/P1.patch) applies to the BigSurface and HID revisions pinned in [inputs.lock.json](drivers/inputs.lock.json). The build adds two inherited IOService declarations to a **temporary** SDK header for the tested HID ABI. It compiles BigSurface, BigSurfaceHIDDriver and VoodooInput and verifies both the executable and descriptor against [expected.json](drivers/expected.json). Run `python3 panel/build.py --prepare-only` to check source preparation without a linker build.
- [The packaging manifest](template/releases.lock.json) pins OpenCore and eight other official release archives. Only named files are copied, including the original VoodooSerial and VoodooGPIO plugins from BigSurface 6.5. The older VoodooSerial header revision for compiling P1 is deliberately listed separately. No firmware assets for unrelated radios are needed.
- [S4](../docs/S4.md) comes from the matching S2, S3 and S4 patches and [wireless lock file](../sources.lock.json). Unmodified firmware is embedded in the driver under the [Marvell notice](../notices/AirportMarvell.md).
- The compiled EFI files, personalized boot profiles, firmware and macOS SDKs are excluded from the Git tree. The release contains a neutral USB kit and a separate corresponding source archive with projects, licenses, scripts and app sources. The source archive includes unpacked upstream driver code for inspection. The build commands use the original, hash-pinned downloads, which include separate development dependencies. Checkouts do not contain a complete offline SDK or compiler.

先构建已有的 S4，再构建并校验 P1、T1 与 VoodooInput。`panel/package.py` 只允许清单中的文件，通过校验后才生成 ZIP。`--exercise-setup` 仅用于可信的本机构建，会在临时目录执行配置工具。GPIO 和串口二进制取自 BigSurface 6.5，编译 P1 时使用的头文件版本单列。压缩包内的 `SHA256SUMS.before-setup` 对应尚未填写本机信息的出厂文件。不同压缩库可能影响 ZIP 本身的哈希，请逐项比对内部文件。

## Build Surface Control / 编译控制台

On an Intel or Apple silicon Mac with Xcode and Python 3, the build targets x86-64 and ad hoc signs a local application. A local build can differ in UUID, signature and SDK version. The included macOS disk-image recipe uses standard hdiutil and produces a drag-and-drop image. Its Finder artwork and bytes may differ from the published DMG.

```bash
cd panel/control
python3 tests/run.py
bash app/build.sh
bash dmg/create.sh
```

The published Intel binaries were cross-built with Clang from Swift 6.4.2, a macOS 27.0 SDK, ld64.lld and apple-codesign 0.29.0. For a matching Linux cross-build, set `PATH` to that toolchain, `DARWIN_ROOT` to the Darwin SDK bundle, `SDK` to the macOS SDK root and `RCODESIGN` to the verified rcodesign binary. Supply your own authorized SDK. `tests/exitcheck.py` uses llvm-nm, llvm-objdump and `SDK` to inspect the Intel shutdown path. `Expected.sha256` lists the four installed files. From `panel/control` run `(cd "out/Surface Control.app" && sha256sum -c ../../Expected.sha256)` to compare a reference cross-build.

`SurfacePro6-P1-Sources.zip` includes P1.1.1 in `project/panel/control` and the fallback app in `SurfaceControl-P1.1`. Both use the commands above from their own app-source directory. The release DMGs contain the same installed app folder name. Install just one.

macOS 上用 Xcode 构建 Intel 应用，脚本仅对产物进行本地签名。发布版由 Linux 交叉构建，应用包内的四个文件可对照 `Expected.sha256`。本机 Xcode、签名和磁盘映像外观均可能不同。两版的源码与测试分别提供，向系统授权时只选择实际安装的那份。

## Terms / 许可

- Wireless tools, S2–S4 patches and `panel/build.py` use the repository's [GPL-2.0-only](../LICENSE).
- P1 driver patch, the fernrelay control app, preparation scripts, profiles, package and kit tests use [GPL-3.0-only](LICENSE). Individual dependencies, including the separately built VoodooInput, retain their original licenses. See [notices](NOTICES.md) and [full credits](../CREDITS.md).
- 原作者版权与组件许可保持不变。分发含驱动的包时请保留对应源码、构建脚本、各项许可和固件声明。
