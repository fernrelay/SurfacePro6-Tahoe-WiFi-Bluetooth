# Credits and licenses · 致谢与许可

[English guide](README.md) · [中文教程](README.zh-CN.md) · [Exact inputs](sources.lock.json)

## Project scope · 本项目分工

**fernrelay** adapted an existing 88W8897 driver to the tested Surface Pro 6 configuration, wrote the [S2 patch](patches/S2.patch), [S3 connection changes](patches/S3.patch) and [S4 group key update](patches/S4.patch), packaged a Linux build, and recorded the results and limitations of the hardware tests. The original Wi-Fi implementation and the Bluetooth compatibility plugin belong to their respective upstream projects.

**fernrelay** 的工作包括移植已有的 88W8897 驱动、制作 [S2](patches/S2.patch)、[S3](patches/S3.patch) 与 [S4](patches/S4.patch) 补丁、整理 Linux 构建和检查工具、记录实机结果与已知问题。原始 Wi-Fi 驱动和蓝牙兼容组件由以下上游作者开发。这里的「系统菜单」指从 macOS 的 Wi-Fi 界面操作第三方驱动。

## Wireless source · 无线驱动源码

| Project | Contribution · 贡献 |
| --- | --- |
| [Xiufeng-dev/AirportMarvell · 70fba6352](https://github.com/Xiufeng-dev/AirportMarvell/tree/70fba6352453e62bf5bef9fa62e5a04efad34bcd) | Base 88W8897 controller, HAL, overlay, firmware wrapper and import scripts. 原有的系统菜单驱动、硬件抽象层、固件封装与源码导入工具。 |
| [laobamac/itlwm · 83c423ec5](https://github.com/laobamac/itlwm/tree/83c423ec5e9791d4f0a5a42cc97e98133642230a) | Shared Tahoe WCL, Skywalk and net80211 sources used for this build. 本次构建实际使用的 Tahoe 无线接口与共享源码。 |
| [OpenIntelWireless/itlwm](https://github.com/OpenIntelWireless/itlwm/tree/v2.2.0) · [OpenBSD](https://github.com/openbsd/src/tree/master/sys/net80211) | Original AirportItlwm, itl80211 and net80211 lineage. 感谢 zxystd 和上游贡献者维护的基础代码。 |
| [Linux mwifiex](https://github.com/torvalds/linux/tree/master/drivers/net/wireless/marvell/mwifiex) | Marvell command and data-path reference. For S3 see the [event handler](https://github.com/torvalds/linux/blob/master/drivers/net/wireless/marvell/mwifiex/sta_event.c) and [firmware definitions](https://github.com/torvalds/linux/blob/master/drivers/net/wireless/marvell/mwifiex/fw.h). 固件命令、事件与数据路径参考。 |
| [Eric Chan / Ersiter](https://github.com/Ersiter/Eric-AirportItlwm) | Credited by AirportMarvell for interface guidance. 上游致谢的 macOS 接口指导。 |
| Marvell International Ltd. | `pcie8897_uapsta.bin` in the upstream archive, subject to the [Marvell firmware terms](notices/AirportMarvell.md). 固件属于第三方，单独适用其许可。 |

Further reading on the system Wi-Fi interface · 系统无线接口的背景资料　[ForbiddenItlwm, How it works](https://github.com/retropineaple/ForbiddenItlwm/blob/main/docs/HOW-IT-WORKS.md).

## Bluetooth and device setup · 蓝牙和实机环境

- [Acidanthera BrcmPatchRAM 2.7.2](https://github.com/acidanthera/BrcmPatchRAM/releases/tag/2.7.2) supplies the unmodified **BlueToolFixup** plugin. [Lilu 1.7.2](https://github.com/acidanthera/Lilu/releases/tag/1.7.2) loads before it. [OpenCorePkg 1.0.8](https://github.com/acidanthera/OpenCorePkg/releases/tag/1.0.8) provides the bootloader and validator. 蓝牙使用原版兼容插件，测试采用 USB 传输与本机端口映射。
- [USBToolBox tool](https://github.com/USBToolBox/tool) and [USBToolBox kext 1.2.0](https://github.com/USBToolBox/kext/releases/tag/1.2.0) support per-device USB mapping. 每台机器需要自行核对端口。
- [stefanospin7 / Surface Pro 6 Tahoe](https://github.com/stefanospin7/surface-pro-6-hackintosh-tahoe/tree/f4120abc015504567a68356f6f64b3b5344743ca) supplied the platform baseline and a separate Wi-Fi helper workflow. See the author's [peripheral notes](https://github.com/stefanospin7/surface-pro-6-hackintosh-tahoe/blob/main/docs/peripherals.md) for the earlier Bluetooth transport settings, internal audio limitations and external adapter approach. 本项目沿用整机配置经验和蓝牙参数，实测内置控制器，没有使用外接 UB500。
- [samjay22/MarvellW8897](https://github.com/samjay22/MarvellW8897) and the [Surface WiFi approach](https://github.com/varkadere/Surface-WiFi-macOS) are related work on an Ethernet-style interface. 早期方案通过独立应用选网，S2 部署时应避免两套驱动同时接管同一设备。
- [Xiashangning/BigSurface](https://github.com/Xiashangning/BigSurface/releases/tag/v6.5), [IPTSDaemon](https://github.com/Xiashangning/IPTSDaemon/releases/tag/v1.4) and the VoodooInput, VoodooSerial and VoodooGPIO contributors support other devices in the test setup. 键盘盖、触屏和电池在已有整机环境中测试，相关改动未打包进这里。

## Build dependencies · 构建依赖

- [Acidanthera MacKernelSDK · 3f750085c](https://github.com/acidanthera/MacKernelSDK/tree/3f750085caa17ec3a7880f11c11bf4f48cd6a164) provides headers and kernel libraries. See its [APSL 2.0 license](https://github.com/acidanthera/MacKernelSDK/blob/3f750085caa17ec3a7880f11c11bf4f48cd6a164/LICENSE.txt) and individual notices.
- [tpoechtrager/cctools-port · e79d784d6](https://github.com/tpoechtrager/cctools-port/tree/e79d784d667816e4b15a0abd78828f9abb0a0b99) supplies the Mach-O linker sources. [LLVM/Clang](https://llvm.org/) and libraries come from the [Ubuntu archive](https://archive.ubuntu.com/ubuntu/). [GNU GCC](https://gcc.gnu.org/) runs the host-side test harnesses.
- [sources.lock.json](sources.lock.json) records exact URLs and SHA-256 values. 该清单固定构建所用的源码和工具包版本。SDK、编译器和链接器沿用各自许可。

## P1 · Touch, power, control app and USB kit / 触屏、电源、控制台及公开引导

See the [component-by-component notices](panel/NOTICES.md) for BigSurface, BigSurfaceHIDDriver, VoodooInput, VoodooGPIO, VoodooSerial, OpenCore, BrightnessKeys, the other kexts and the Linux profile reference. [P1 source inputs](panel/drivers/inputs.lock.json) and [upstream release hashes](panel/template/releases.lock.json) identify the exact versions. The [P1 release](https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth/releases/tag/p1) provides the original P1.1 fallback app, P1.1.1, and corresponding source in addition to the public starter kit.

特别感谢 Xiashangning 的 Surface 硬件驱动和 IPTSDaemon、Voodoo 项目的输入和总线驱动、Acidanthera 的 OpenCore 和兼容组件。项目新增 P1 的电池初始化修正、触控手势和校准、工作模式与机身电源键接口、Surface 控制台和公开版准备脚本。引导包采用独立 USB 端口表。原实测方案另用 USBToolBox、[SimpleHDA](https://github.com/laobamac/SimpleHDA) 等组件，公开包未附带这些项目。详见[分项来源与许可](panel/NOTICES.md)。

## Redistribution · 分发边界

[GPL-2.0-only](LICENSE) applies to the wireless patches and original build tools. The build preserves original notices and adds a dated modification notice to changed source files (eleven files in S2, twelve in S3 and six in S4, with overlap). The [AirportMarvell notice](notices/AirportMarvell.md) and [itlwm license](notices/itlwm-LICENSE.txt) are verbatim upstream documents. The source instructions inside the upstream notice describe its own release. For this port, use the revisions in the lock file.

The public Git tree ships no firmware or compiled kernel extension. The S4 kext inside the separate EFI release **embeds unmodified firmware** for Marvell silicon. Keep its notice and disclaimer with any permitted redistribution and respect the separate terms. Anyone redistributing compiled GPL-covered code should also provide the complete corresponding source and necessary scripts under the applicable license.

无线补丁和工具采用 GPL-2.0-only。构建时保留上游声明，在有改动的源码文件中附上作者和日期。Git 源码树不含驱动二进制或固件。单独发布的 EFI 压缩包中，S4 驱动内嵌未修改的 Marvell 固件，仅用于 Marvell 硬件。分发时应保留各项许可、声明及相应源码。

P1 driver patch and Surface Control / P1 驱动补丁和控制台采用 [GPL-3.0-only](panel/LICENSE)。[P1 build and licensing details / 构建与许可](panel/README.md)。
