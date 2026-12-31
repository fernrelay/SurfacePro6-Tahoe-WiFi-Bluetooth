# Surface Pro 6 · Built-in Wi-Fi and Bluetooth on macOS Tahoe

**[简体中文](README.zh-CN.md) · [S4 test results](docs/S4.md) · [USB test guide](docs/USB.md) · [How S2 works](docs/S2.md) · [Credits & licenses](CREDITS.md)**

**Use the built-in Wi-Fi and Bluetooth radios from the standard macOS menus.** On our Surface Pro 6 we joined a network from the menu bar, paired AirPods in System Settings, streamed video with audio over Bluetooth, and reconnected the earbuds after returning them to their case. This setup uses no external adapters or separate Wi-Fi app.

## P1 update · USB starter EFI and Surface Control

**[Download the EFI kit](https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth/releases/download/p1/SurfacePro6-EFI-P1-S4.zip)** · **[Surface Control P1.1.1](https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth/releases/download/p1/SurfaceControl-P1.1.1.dmg)** · [Install and roll back](docs/P1.md) · [All files and hashes](https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth/releases/tag/p1)

| Starting point | What to update |
| --- | --- |
| First trial on an existing Tahoe installation | Get both files above. Extract the ZIP, read `START-HERE.txt`, prepare a local profile and boot a spare FAT32 USB. |
| Working S4 | The wireless stack is unchanged. Boot the P1 drivers from USB to try the new touch, power and lock controls. |
| P1 driver already connected | Only the DMG update is optional. Keep P1.1 if the keyboard works for you. [P1.1 fallback](https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth/releases/download/p1/SurfaceControl-P1.1.dmg) |

- **Touch and Type Cover** — Nine-point calibration and four validation targets, steadier taps, single-finger scrolling and hold-to-drag. Touch requires a separate IPTSDaemon.
- **Power and lock** — Normal, saver and performance with firmware readback. On AC or a rejected saver request, the app tries normal with a dimmer panel. P1.1 improves short-press lock, brightness restoration and shutdown.
- **On-screen keyboard** — Chinese and English typing. P1.1.1 separates key posting from optional field recognition, moves permission setup to an explicit action and pauses during secure input.
- **Evidence** — Internal P1 booted without USB. Small targets improved after calibration. We saw no accidental taps during single-finger scrolling. Lock, brightness restoration and shutdown worked with P1.1. The new P1.1.1 app and complete public EFI have only been verified offline.

> [!IMPORTANT]
> **Test on spare USB first.** The public kit uses a separate USB map, text picker and placeholder identity. It omits the personal EFI, internal installer and dedicated onboard audio driver. Keep your working boot path. See [hardware scope and limitations](docs/P1.md).

## Built-in wireless results

**[S4 field test](docs/S4.md) · Wi-Fi was stable during this run.** One Surface Pro 6 running macOS Tahoe 26.7.5 (25G450) booted S4 from USB. Over about 20 minutes, the driver handled one group key update, first observed at +327 s. We saw **zero disconnects, zero reconnects** and no interruption in use. Longer sessions and other access points still need testing.

**Internal boot confirmed.** After removing the USB drive and starting from the internal disk, the tester confirmed the S4 marker, an automatic Wi-Fi connection and a new web page loading.

**Known limits** · AirPods playback can cut out while Bluetooth settings are open. Leaving that pane restored sound on this machine. S4 changes Wi-Fi only and keeps the same Bluetooth setup. AirDrop, Handoff and iPhone Mirroring remain unsupported.

The macOS interface uses community drivers. The Marvell 88W8897 runs [Xiufeng-dev/AirportMarvell](https://github.com/Xiufeng-dev/AirportMarvell) with Tahoe interfaces from [laobamac/itlwm](https://github.com/laobamac/itlwm). Bluetooth uses [Acidanthera BlueToolFixup](https://github.com/acidanthera/BrcmPatchRAM/releases/tag/2.7.2). For a wireless-only update, follow the [USB guide](docs/USB.md) using a copy of your own working configuration.

> [!WARNING]
> **S2 can disconnect repeatedly, roughly every two minutes on one Surface.** Wi-Fi stayed on and the problem continued with System Settings closed. Selecting the network again restored connectivity. Automatic reconnect at boot worked, but recovery after a drop was unreliable. [Measurements](docs/S2.md#disconnects) · [Recovery](docs/USB.md#if-something-goes-wrong).

[S3](docs/S3.md) recorded one drop with automatic recovery. It later booted from the internal disk, rejoined automatically and loaded a new page. Keep the last version that works on your machine.

## S2 baseline on the test device

| Check | Observation |
| --- | --- |
| Hardware | Surface Pro 6, Core i5-8250U, 8 GB RAM, 128 GB storage. OpenCore 1.0.8. |
| Wi-Fi · PCIe `11ab:2b38` | Scanned and joined from the macOS Wi-Fi menu. Obtained IPv4 and a default route. A new web page loaded. |
| Restart | Two USB boots including a cold start, then a direct internal boot. Wi-Fi reconnected automatically on the repeat tests. |
| Bluetooth · USB `1286:204c` | AirPods paired and played audio. Case reconnect worked during Bluetooth testing. Streaming video with AirPods worked on S2. |
| Other devices | The existing Type Cover, touchpad, touchscreen and battery readout kept working on the test setup. Those drivers are outside this package. |

**Known audio issue** — Leaving System Settings → Bluetooth open can interrupt or silence AirPods even while playback advances and the device stays connected. The same interruption occurred with a downloaded track. Moving back to General or Wi-Fi restored sound on this unit. Online buffering alone cannot explain this. Close the Bluetooth pane after pairing. The cause is under investigation.

**Limits** — AirDrop and Handoff are unsupported. No `awdl0` interface appeared in the S2 check. This project does not enable iPhone Mirroring. Sleep/wake, sustained throughput, roaming, WPA3, enterprise networks and other OS builds remain unverified here. Kernel extensions can prevent startup. Keep a separate, tested way back into your system.

## Optional wireless-only S4 build

Use an **x86-64 Ubuntu 24.04** environment, including WSL 2. Use Python 3.11 or later. The package installation below is for the Linux build host only.

```bash
sudo apt update
sudo apt install -y git build-essential python3 patch ca-certificates libllvm20 libxml2-dev zlib1g-dev libssl-dev liblzma-dev
git clone https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth.git
cd SurfacePro6-Tahoe-WiFi-Bluetooth
python3 build.py fetch
python3 build.py build --variant s4 --offline -j 4
(cd out/S4 && sha256sum -c SHA256SUMS)
```

- `fetch` verifies ten [pinned inputs](sources.lock.json), including source archives, Clang packages and linker sources. The upstream archive includes licensed Marvell firmware. Review [its terms](notices/AirportMarvell.md) before building.
- `build` runs the tests, builds in temporary storage and checks the executable and plist against the hardware-tested hashes. Use `python3 build.py test --variant s4 --offline` for just the tests after fetching.
- Output goes to `out/S4/SP6W4.kext`. The builder leaves EFI partitions alone and refuses to replace an existing `out/S4`. Use `--out another-directory` for a fresh output.
- A failed checksum, patch mismatch or different build is a stop signal. See [build details and expected hashes](docs/S4.md).

Pass `--variant s4` explicitly. Build the earlier version with `python3 build.py build --variant s3 --offline`. Omitting `--variant` still selects S2 for compatibility with existing scripts.

## Testing a wireless-only change on USB

1. Read the **[USB test and recovery guide](docs/USB.md)** before editing anything. Start with a working bootable USB copy and keep the internal EFI unchanged.
2. Configure the new Wi-Fi bundle and upstream BlueToolFixup on the copy. Disable other drivers targeting the same radio. Compare the copy with `python3 tools/audit.py --variant s4 /path/to/EFI/OC` and run the matching `ocvalidate`.
3. Boot the installed macOS from the test USB. Run `bash tools/check` from this repository on macOS. Test networking, audio and a second cold boot. If it stalls, return to the known-good boot path.

The status tool prints counters and interface checks. It does not print network names, addresses or device names. When reporting a problem, share the OS build, hardware IDs, check output and the last successful step. Keep full EFI folders, account details and raw crash logs private.

## Attribution

The system-menu driver originated with **Xiufeng-dev**. The Tahoe interface builds on **laobamac** and **OpenIntelWireless**. **Acidanthera** supplies the Bluetooth compatibility plugin, Lilu and OpenCore. The [Surface Pro 6 work by stefanospin7](https://github.com/stefanospin7/surface-pro-6-hackintosh-tahoe) provided a working reference. See [all contributors, upstream revisions and redistribution terms](CREDITS.md).

The wireless patches and original build tools use [GPL-2.0-only](LICENSE). The P1 driver patch and Surface Control use [GPL-3.0-only](panel/LICENSE). Third-party components keep their own license terms. See [P1 component credits](panel/NOTICES.md) and [reproduction instructions](panel/README.md). The release excludes personal boot backups, device identities and recovery keys.
