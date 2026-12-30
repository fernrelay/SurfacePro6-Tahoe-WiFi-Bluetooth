# 用独立 U 盘测试

[返回简介](../README.zh-CN.md) · [English](USB.md) · [构建和检查细节](S2.md) · [S4 实测](S4.md)

本指南只改无线网络和蓝牙。适合已经能启动 Tahoe 26.7.5 的 Surface Pro 6。驱动调用了 macOS 私有接口，下文的 Darwin 版本范围只控制 OpenCore 何时加载驱动。目前仅实测 **25G450**，系统更新后接口可能改变。

## 1. 留好恢复路径

- 核对硬件。无线网卡的 PCIe ID 为 `11ab:2b38`，蓝牙的 USB ID 为 `1286:204c`。检查时拔掉外接蓝牙适配器。
- 保留可以独立开机的内置引导，私下备份当前 EFI。请用一只**已能启动的独立 U 盘**，先用自己的引导副本进入一次已安装的 macOS。在 U 盘之外也留一份能开机的原版目录。
- 保持原有 FileVault 和安全设置。若已开启文件保险箱，请自行保管好恢复密钥。如果平时依赖蓝牙键鼠，准备好有线输入设备。
- 项目没有提供整套 EFI、USB 映射或设备身份信息。不要套用其他机器的 PlatformInfo，也不要公开自己的配置文件。

## 2. 只编辑测试副本

以下步骤使用 S4。每次只启用一个无线驱动。测试 [S3](S3.md) 时，将驱动路径换为 `out/S3/SP6W3.kext`、`BundlePath` 换为 `SP6W3.kext`、构建和核对参数换为 `--variant s3`，开机后应显示 `Driver  S3`。

先按[构建步骤](../README.zh-CN.md)生成 S4。将 `out/S4/` 里的 `SP6W4.kext` 和 [BrcmPatchRAM 2.7.2](https://github.com/acidanthera/BrcmPatchRAM/releases/tag/2.7.2) 的 **RELEASE** 包里的 `BlueToolFixup.kext` 放入 U 盘 `EFI/OC/Kexts/`。已经有同一组件时先核对版本，避免重复加载。

1. 打开测试副本的 `EFI/OC/config.plist`。在 `Kernel → Add` 中确保 [Lilu 1.7.2](https://github.com/acidanthera/Lilu/releases/tag/1.7.2) 排在 BlueToolFixup 前。实测机先加载 [USBToolBox 1.2.0](https://github.com/USBToolBox/kext/releases/tag/1.2.0)，再加载本机的 `UTBMap.kext`。如果你已有其他可用映射方式，只需核对蓝牙对应的内置 USB 端口是否可用。
2. 在副本里停用旧的 `MarvellW8897Kext.kext`、早期 AirportMarvell 和会接管同一设备的其他 Wi-Fi 驱动。若曾经为外接蓝牙适配器安装占用内置控制器的服务，先确认它不会占用 Marvell。实测机没有加载外接 Realtek 蓝牙固件。测试期间退出独立的 Surface WiFi 应用。
3. 依次加入下面两项。共同字段为 `Enabled = true`、`Arch = x86_64`、`PlistPath = Contents/Info.plist`、`MinKernel = 25.0.0`、`MaxKernel = 25.99.99`。

| BundlePath | ExecutablePath |
| --- | --- |
| `SP6W4.kext` | `Contents/MacOS/AirportMarvell` |
| `BlueToolFixup.kext` | `Contents/MacOS/BlueToolFixup` |

4. 找到 `NVRAM → Add → 7C436110-AB2A-4BBB-A880-FE41995C9F82 → boot-args`。保留原有的其他参数。实测配置包含以下两项，各一次，与已有参数之间用空格隔开。如有其他蓝牙传输方式设置，先核对冲突。

```text
-btlfxboardid bt-transport-override=0
```

OpenCore 可能保留 NVRAM 原值，部分设置在拔掉 U 盘后仍可能存在。请记下原值，若实际加载情况不同，在本机核对生效参数。避免为测试直接清空 NVRAM。

## 3. 本地检查 U 盘副本

在构建机上的仓库根目录运行第一条。示例路径都换成自己的 **U 盘副本**。第二条使用与本机引导相同版本的 [OpenCore](https://github.com/acidanthera/OpenCorePkg/releases/tag/1.0.8) 所带的 `ocvalidate`。

```sh
python3 tools/audit.py --variant s4 "/path/to/EFI/OC"
ocvalidate "/path/to/EFI/OC/config.plist"
```

`audit.py` 会核对已启用的无线驱动、Lilu 顺序、S4 和 BlueToolFixup 可执行文件哈希、S4 元数据以及选定的蓝牙参数。工具按本项目的文件名和版本核对。退出码 `0` 为所查字段匹配，`1` 表示有差异，`2` 表示副本不完整或无法读取。请在启动前逐项核对差异。两个工具都无法确认物理 USB 映射、生效的 NVRAM、整机兼容性或实际无线功能。

## 4. 从 U 盘启动并验证

1. 保存工作后关机。插入测试 U 盘，按住音量减，再按电源。出现 Surface 标志后松开音量减。出现引导菜单时选择**已经安装好的 macOS**，不要进安装器。
2. 在「系统设置 → Wi-Fi」里展开「其他网络」，连接自己的网络，打开一个新网页。在 macOS 的仓库目录中，使用普通用户运行下面一行。

```sh
bash tools/check
```

3. 检查 `Driver  S4`、无线接口和 IPv4 默认路由。实测机接口为 `en2`，其他机器编号可能不同。VPN、纯 IPv6 网络或额外网卡会影响路由检查。
4. 蓝牙部分核对 `Marvell USB 1286:204c  1`、`BlueToolFixup  1`、`Bluetooth  on` 和 `USB transport  1`。加载兼容组件后，系统信息可能显示 `THIRD_PARTY_DONGLE`，还需一起看 USB 设备 ID。配对耳机后离开蓝牙页面，先播放本地音频，再播放在线视频。试一下耳机放回盒子后取出能否重连。
5. 复查键盘、触控板、触屏和电池读数，正常关机后再从 U 盘冷启动一次。确认不借助独立应用也能自动重连。保留这只 U 盘用于测试。以上步骤不会自动替换内置引导。

## 常见情况

| 现象 | 先做什么 |
| --- | --- |
| 卡进度条或内核崩溃 | 不要反复尝试同一故障配置。关机后拔掉 U 盘，用原内置引导恢复工作，再离线还原 U 盘副本。 |
| 系统 Wi-Fi 有开关但列表为空 | 查看 S4 标记、服务、扫描请求、提交记录和完成计数。确保只有一个驱动接管这块网卡。 |
| S4 出现中断 | 比较断开、完成连接、组密钥更新和失败计数，记录是否手动重连。收到 0 次只说明这段时间未观察到更新。[S4 对照](S4.md) |
| S3 连接中断后自行恢复 | 观察固件断开和完成连接的次数变化。记录是否手动选网，保留备用网络。[实测记录](S3.md) |
| S2 突然断开网络，Wi-Fi 开关仍然开启 | 方便时先运行 `bash tools/check`。再手动点选原网络，这台实测机可以这样恢复。重连后再看连接完成计数，并记录掉线前是否刚唤醒、扫描或正在上网。重要工作请留备用连接。 |
| 拿到 IPv4 仍打不开网页 | 分别核对路由、VPN 和 DNS。驱动计数无法证明实际联网。 |
| 蓝牙开关能打开但搜不到设备 | 核对真实 USB ID、端口映射、USB 传输方式、Lilu 顺序、BlueToolFixup 和本次生效的启动参数。 |
| 打开蓝牙页时耳机仍连接却没声音 | 在 S2 上，播放已下载的歌曲并从「通用」切到「蓝牙」时也能复现。回到「通用」声音即恢复。先离开蓝牙页，配对关系可以保留。这个对照还不能区分设备搜索、无线干扰和音频通道变化。 |

反馈问题只需给出硬件型号、系统构建号、检查摘要和最后成功的一步。请勿上传原始配置或整份诊断日志。
