# Surface Pro 6 · macOS Tahoe 内置 Wi-Fi 与蓝牙

**[English](README.md) · [S4 实测](docs/S4.md) · [U 盘测试与恢复](docs/USB.zh-CN.md) · [S2 技术说明](docs/S2.md) · [上游项目与许可](CREDITS.md)**

**在这台 Surface Pro 6 上，内置 Wi-Fi 和蓝牙都能从 macOS 自带界面操作。** 从菜单栏选网络，在「系统设置 → 蓝牙」里配对 AirPods。我们试过一边看在线视频一边用耳机听声音，耳机放回盒子后再取出也能重连。无需外接网卡、蓝牙适配器或独立的 Wi-Fi 管理应用。

## P1 更新 · 内置无线、触屏与控制台

**[下载 EFI 试用包](https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth/releases/download/p1/SurfacePro6-EFI-P1-S4.zip)**　**[下载控制台 P1.1.1](https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth/releases/download/p1/SurfaceControl-P1.1.1.dmg)**　[中文安装与回退](docs/P1.zh-CN.md)　[全部附件和校验值](https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth/releases/tag/p1)

| 你现在用的版本 | 这次怎么更新 |
| --- | --- |
| 第一次试用，已装 Tahoe | 下载上面两个文件。先解压 ZIP，读 `START-HERE.txt`，生成本机配置，再从备用 FAT32 U 盘启动。 |
| 已经在用 S4 | 原来的系统 Wi-Fi 和蓝牙方案保留。要用新触控、调档和锁屏功能，请先从 U 盘试 P1 驱动。 |
| 已显示「P1 · 驱动已连接」 | 只需按需更新 DMG。P1.1 键盘正常也可以不换。[P1.1 回退包](https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth/releases/download/p1/SurfaceControl-P1.1.dmg) |

- **触屏和键盘盖**　九点校准加四点验证，改善小按钮偏移。轻点防抖，单指滑动滚动，按住再拖拽。另需 IPTSDaemon。
- **工作模式和锁屏**　普通、续航、性能三档，显示实际固件回读。接电或续航档被拒绝时，尝试普通档加内屏调暗。P1.1 改善短按电源键锁屏、亮度恢复和关机退出。
- **屏幕键盘**　支持中英文输入。P1.1.1 将按键与自动弹出权限分开，改为手动打开授权设置，安全输入时暂停。
- **验证范围**　实测机可拔盘启动 P1，完成校准后小按钮更准，单指滚动未误点。P1.1 下锁屏、亮度恢复和关机正常。P1.1.1 与公开 EFI 整包目前只做过离线验证。

> [!IMPORTANT]
> **请先用备用 U 盘。** 公开包使用独立 USB 映射、文字菜单和空白身份模板，不含私人 EFI、内置盘安装脚本或板载音频专用驱动。原机型与实测条件见[更新说明](docs/P1.zh-CN.md)。保留你自己的可启动备份，切勿直接覆盖内置盘。

## 内置 Wi-Fi 和蓝牙的实测情况

**[S4 实测](docs/S4.md) · 本轮 Wi-Fi 基本稳定。** 在一台运行 macOS Tahoe 26.7.5（25G450）的 Surface Pro 6 上，用 U 盘启动 S4，连续使用约 20 分钟。第 327 秒观察到一次组密钥更新。期间断开 **0 次**，重连 **0 次**，实际使用没有中断。长期表现和其他路由器仍需验证。

**拔盘直启也已验证。** 移除 U 盘，从内置盘开机，进入桌面后确认正在运行 S4。Wi-Fi 自动重连，能打开新网页。

**已知限制**　平时配对、播放和重连可用。停留在蓝牙设置页时，AirPods 可能断音，离开该页可恢复。S4 只改 Wi-Fi，蓝牙配置沿用原方案。暂不支持隔空投送、接力和 iPhone 镜像。

系统菜单由 macOS 提供，硬件通过社区驱动接入。内置 Marvell 88W8897 使用 [Xiufeng-dev/AirportMarvell](https://github.com/Xiufeng-dev/AirportMarvell) 和 [laobamac/itlwm](https://github.com/laobamac/itlwm) 的 Tahoe 接口，蓝牙使用 [Acidanthera 的 BlueToolFixup](https://github.com/acidanthera/BrcmPatchRAM/releases/tag/2.7.2)。已有可用引导时，优先在自己的副本上按[无线配置教程](docs/USB.zh-CN.md)测试。

> [!WARNING]
> **S2 会反复断联，测试机上曾约两分钟一次。** Wi-Fi 开关仍然开启，关闭系统设置后也会断开，手动重新选择网络可以恢复。冷启动能自动重连，使用中掉线后自动恢复不可靠。[实测数据](docs/S2.md#disconnects) · [恢复方法](docs/USB.zh-CN.md#常见情况)。

[S3 实测](docs/S3.md)曾记录一次掉线并自动恢复。S3 随后通过内置盘启动、自动联网和新网页访问验证，可保留为回退版本。

## S2 实机基线

| 项目 | 实测情况 |
| --- | --- |
| 硬件 | Surface Pro 6，酷睿 i5-8250U，8 GB 内存，128 GB 存储，OpenCore 1.0.8。 |
| Wi-Fi · PCIe `11ab:2b38` | 系统菜单可扫描、连接。取得 IPv4 地址，默认路由经过该网卡，能打开新网页。 |
| 开关机 | 从 U 盘启动两次，第二次经过完整关机。之后拔掉 U 盘从内置盘直启。后两次均能自动重连并上网。 |
| 蓝牙 · USB `1286:204c` | AirPods 能配对和播放。蓝牙测试时放回耳机盒再取出可以重连。S2 下已试过一边联网看视频一边用耳机听声音。 |
| 其他硬件 | 实测机原有的键盘盖、触控板、触屏和电池读数继续正常。这些设备的驱动需要另行配置。 |

**已知音频问题**　打开「系统设置 → 蓝牙」时，AirPods 会静音或断续，播放进度继续走，耳机仍显示已连接。使用已下载的本地歌曲也能复现，切回「通用」或 Wi-Fi 页面后声音恢复。单靠在线播放缓冲无法解释这个现象。配对后建议先关掉蓝牙设置页。具体原因还在排查。

**适用范围**　S2 检查没有发现 `awdl0` 接口。当前不支持隔空投送和接力，也无法借此启用 iPhone 镜像。睡眠唤醒、长时间吞吐量、漫游、WPA3、企业网络和其他系统版本尚未在这台设备上充分验证。内核扩展有导致无法开机的风险，请保留可独立启动的恢复方案。

## 仅自行编译无线驱动时使用以下步骤

构建环境为 **x86-64 Ubuntu 24.04**，可以用 WSL 2。需要 Python 3.11 或更高版本。下面的安装命令仅用于 Linux 构建环境。

```bash
sudo apt update
sudo apt install -y git build-essential python3 patch ca-certificates libllvm20 libxml2-dev zlib1g-dev libssl-dev liblzma-dev
git clone https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth.git
cd SurfacePro6-Tahoe-WiFi-Bluetooth
python3 build.py fetch
python3 build.py build --variant s4 --offline -j 4
(cd out/S4 && sha256sum -c SHA256SUMS)
```

- `fetch` 按[版本和哈希清单](sources.lock.json)校验十个输入文件，包括上游源码包、Clang 软件包和链接器源码。上游包包含 Marvell 固件，构建前请阅读[固件许可](notices/AirportMarvell.md)。
- `build` 会运行测试，在临时目录编译，并将驱动和配置文件与实机版本的哈希逐一核对。下载完成后也可以只运行 `python3 build.py test --variant s4 --offline`。
- 产物为 `out/S4/SP6W4.kext`。脚本不会挂载或修改 EFI，也不会覆盖已有的 `out/S4`。再次构建时可以加 `--out 另一个目录`。
- 如果下载校验、补丁应用或产物校验失败，先暂停部署。详见[构建流程和预期哈希](docs/S4.md)。

请明确指定 `--variant s4`。构建回退版可用 `python3 build.py build --variant s3 --offline`。为了兼容旧脚本，省略 `--variant` 仍生成 S2。

## 仅替换无线驱动的 U 盘测试

1. 先看 **[U 盘测试与恢复指南](docs/USB.zh-CN.md)**。从自己能正常开机的引导副本开始，保留内置 EFI。
2. 在副本里配置 S4 和上游 BlueToolFixup，停用会同时接管这块网卡的其他驱动。运行 `python3 tools/audit.py --variant s4 /路径/EFI/OC` 核对配置，再运行对应版本的 `ocvalidate`。
3. 从测试 U 盘引导已安装的 macOS，在仓库目录里运行 `bash tools/check`。实测上网、耳机播放和再次冷启动。遇到卡住，优先恢复到原有引导。

只读检查只输出计数和接口状态，不显示网络名、地址或耳机名称。反馈问题时，提供系统构建号、硬件型号、检查结果和最后成功的一步即可。请保留自己的 EFI、账号资料和原始崩溃日志，避免公开上传。

## 致谢

系统 Wi-Fi 菜单驱动来自 **Xiufeng-dev**，Tahoe 接口建立在 **laobamac** 与 **OpenIntelWireless** 的工作上，**Acidanthera** 提供蓝牙兼容组件、Lilu 和 OpenCore。[stefanospin7 的 Surface Pro 6 项目](https://github.com/stefanospin7/surface-pro-6-hackintosh-tahoe)提供了整机配置参考。详细分工、上游版本与许可请见[致谢清单](CREDITS.md)。

无线补丁与原构建工具采用 [GPL-2.0-only](LICENSE)。P1 驱动补丁和控制台采用 [GPL-3.0-only](panel/LICENSE)。EFI 使用的第三方组件各自保留原许可。请查看 [P1 组件来源](panel/NOTICES.md)和[可复现构建说明](panel/README.md)。公开发布不包含本机身份、私人引导备份或恢复密钥。
