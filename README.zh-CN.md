# Surface Pro 6 · macOS Tahoe 内置 Wi-Fi 与蓝牙

**[English](README.md) · [S3 实测](docs/S3.md) · [U 盘测试与恢复](docs/USB.zh-CN.md) · [S2 技术说明](docs/S2.md) · [上游项目与许可](CREDITS.md)**

我们在一台运行 **macOS Tahoe 26.7.5（25G450）** 的 Surface Pro 6 上，用系统设置里的 **Wi-Fi 菜单**连接了内置 Marvell 88W8897 网卡，同时用 **AirPods** 收听在线视频的声音。测试时没有接外置网卡或蓝牙适配器，也无需单独的 Wi-Fi 管理应用。

**S2 和 S3 是基于 [Xiufeng-dev/AirportMarvell](https://github.com/Xiufeng-dev/AirportMarvell) 的实验性补丁**，使用 [laobamac/itlwm](https://github.com/laobamac/itlwm) 提供的 Tahoe 无线接口。蓝牙沿用 [Acidanthera 的 BlueToolFixup](https://github.com/acidanthera/BrcmPatchRAM/releases/tag/2.7.2)。这里公开 Wi-Fi 补丁、可复现构建工具和蓝牙配置方法。请自行准备可启动的 OpenCore 和适合本机的 USB 映射。

**首次试用请选 [S3](docs/S3.md)**。这版调整了连接请求、流量统计和后台扫描。十分钟内记录到一次掉线，随后自动恢复。稍后复查未见新增断开。随后这台 Surface 拔掉 U 盘，从内置盘启动 S3，Wi-Fi 自动重连并能打开新网页。长期稳定性仍待验证，请保留原引导。

> [!WARNING]
> **S2 会反复断联，测试机上曾约两分钟一次。** Wi-Fi 开关仍然开启，关闭系统设置后也会断开，手动重新选择网络可以恢复。冷启动能自动重连，使用中掉线后自动恢复不可靠。[实测数据](docs/S2.md#disconnects) · [恢复方法](docs/USB.zh-CN.md#常见情况)。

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

## 构建与实机一致的 S3

构建环境为 **x86-64 Ubuntu 24.04**，可以用 WSL 2。需要 Python 3.11 或更高版本。下面的安装命令仅用于 Linux 构建环境。

```bash
sudo apt update
sudo apt install -y git build-essential python3 patch ca-certificates libllvm20 libxml2-dev zlib1g-dev libssl-dev liblzma-dev
git clone https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth.git
cd SurfacePro6-Tahoe-WiFi-Bluetooth
python3 build.py fetch
python3 build.py build --variant s3 --offline -j 4
(cd out/S3 && sha256sum -c SHA256SUMS)
```

- `fetch` 按[版本和哈希清单](sources.lock.json)校验十个输入文件，包括上游源码包、Clang 软件包和链接器源码。上游包包含 Marvell 固件，构建前请阅读[固件许可](notices/AirportMarvell.md)。
- `build` 会运行测试，在临时目录编译，并将驱动和配置文件与实机版本的哈希逐一核对。下载完成后也可以只运行 `python3 build.py test --variant s3 --offline`。
- 产物为 `out/S3/SP6W3.kext`。脚本不会挂载或修改 EFI，也不会覆盖已有的 `out/S3`。再次构建时可以加 `--out 另一个目录`。
- 如果下载校验、补丁应用或产物校验失败，先暂停部署。详见[构建流程和预期哈希](docs/S3.md)。

如需复现 S2，运行 `python3 build.py build --variant s2 --offline`。为兼容已有脚本，省略 `--variant` 仍生成 S2。

## 先用 U 盘测试

1. 先看 **[U 盘测试与恢复指南](docs/USB.zh-CN.md)**。从自己能正常开机的引导副本开始，保留内置 EFI。
2. 在副本里配置 S3 和上游 BlueToolFixup，停用会同时接管这块网卡的其他驱动。运行 `python3 tools/audit.py --variant s3 /路径/EFI/OC` 核对配置，再运行对应版本的 `ocvalidate`。
3. 从测试 U 盘引导已安装的 macOS，在仓库目录里运行 `bash tools/check`。实测上网、耳机播放和再次冷启动。遇到卡住，优先恢复到原有引导。

只读检查只输出计数和接口状态，不显示网络名、地址或耳机名称。反馈问题时，提供系统构建号、硬件型号、检查结果和最后成功的一步即可。请保留自己的 EFI、账号资料和原始崩溃日志，避免公开上传。

## 致谢

系统 Wi-Fi 菜单驱动来自 **Xiufeng-dev**，Tahoe 接口建立在 **laobamac** 与 **OpenIntelWireless** 的工作上，**Acidanthera** 提供蓝牙兼容组件、Lilu 和 OpenCore。[stefanospin7 的 Surface Pro 6 项目](https://github.com/stefanospin7/surface-pro-6-hackintosh-tahoe)提供了整机配置参考。详细分工、上游版本与许可请见[致谢清单](CREDITS.md)。

项目补丁和工具采用 [GPL-2.0-only](LICENSE)。其他组件沿用各自许可。公开仓库不含固件、编译好的驱动、私人 EFI 或设备身份信息。
