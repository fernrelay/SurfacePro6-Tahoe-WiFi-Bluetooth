# Surface Pro 6 · Wi-Fi & Bluetooth on macOS Tahoe

**[简体中文](README.zh-CN.md) · [S3 test results](docs/S3.md) · [USB test guide](docs/USB.md) · [How S2 works](docs/S2.md) · [Credits & licenses](CREDITS.md)**

On one Surface Pro 6 running **macOS Tahoe 26.7.5 (25G450)**, the built-in Marvell 88W8897 joined Wi-Fi from **System Settings** and played audio through **AirPods** at the same time. No external radio or separate Wi-Fi app was needed in this test.

**S2 and S3 are experimental patches to [Xiufeng-dev/AirportMarvell](https://github.com/Xiufeng-dev/AirportMarvell)** using [laobamac/itlwm](https://github.com/laobamac/itlwm) for Tahoe’s Wi-Fi interface. Bluetooth uses upstream [Acidanthera BlueToolFixup](https://github.com/acidanthera/BrcmPatchRAM/releases/tag/2.7.2). This repository contains the Wi-Fi changes, reproducible build tools and the Bluetooth configuration tested on this machine. Bring your own working OpenCore setup and USB map.

**Start with [S3 on USB](docs/S3.md).** It updates connection handling, traffic reports and background scans. One ten-minute run recorded a single drop and automatic recovery. A later check found no additional disconnects. On the same Surface, a subsequent boot from the internal disk with the USB removed automatically rejoined Wi-Fi and loaded a new web page. Keep a working fallback while long-term stability is under test.

> [!WARNING]
> **S2 can disconnect repeatedly, roughly every two minutes on one Surface.** Wi-Fi stayed on and the problem continued with System Settings closed. Selecting the network again restored connectivity. Automatic reconnect at boot worked, but recovery after a drop was unreliable. [Measurements](docs/S2.md#disconnects) · [Recovery](docs/USB.md#if-something-goes-wrong).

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

## Build the tested S3 version

Use an **x86-64 Ubuntu 24.04** environment, including WSL 2. Use Python 3.11 or later. The package installation below is for the Linux build host only.

```bash
sudo apt update
sudo apt install -y git build-essential python3 patch ca-certificates libllvm20 libxml2-dev zlib1g-dev libssl-dev liblzma-dev
git clone https://github.com/fernrelay/SurfacePro6-Tahoe-WiFi-Bluetooth.git
cd SurfacePro6-Tahoe-WiFi-Bluetooth
python3 build.py fetch
python3 build.py build --variant s3 --offline -j 4
(cd out/S3 && sha256sum -c SHA256SUMS)
```

- `fetch` verifies ten [pinned inputs](sources.lock.json), including source archives, Clang packages and linker sources. The upstream archive includes licensed Marvell firmware. Review [its terms](notices/AirportMarvell.md) before building.
- `build` runs the tests, builds in temporary storage and checks the executable and plist against the hardware-tested hashes. Use `python3 build.py test --variant s3 --offline` for just the tests after fetching.
- Output goes to `out/S3/SP6W3.kext`. The builder leaves EFI partitions alone and refuses to replace an existing `out/S3`. Use `--out another-directory` for a fresh output.
- A failed checksum, patch mismatch or different build is a stop signal. See [build details and expected hashes](docs/S3.md).

For the earlier build, use `python3 build.py build --variant s2 --offline`. Omitting `--variant` still selects S2 for compatibility with existing scripts.

## Try it on USB first

1. Read the **[USB test and recovery guide](docs/USB.md)** before editing anything. Start with a working bootable USB copy and keep the internal EFI unchanged.
2. Configure the new Wi-Fi bundle and upstream BlueToolFixup on the copy. Disable other drivers targeting the same radio. Compare the copy with `python3 tools/audit.py --variant s3 /path/to/EFI/OC` and run the matching `ocvalidate`.
3. Boot the installed macOS from the test USB. Run `bash tools/check` from this repository on macOS. Test networking, audio and a second cold boot. If it stalls, return to the known-good boot path.

The status tool prints counters and interface checks. It does not print network names, addresses or device names. When reporting a problem, share the OS build, hardware IDs, check output and the last successful step. Keep full EFI folders, account details and raw crash logs private.

## Attribution

The system-menu driver originated with **Xiufeng-dev**. The Tahoe interface builds on **laobamac** and **OpenIntelWireless**. **Acidanthera** supplies the Bluetooth compatibility plugin, Lilu and OpenCore. The [Surface Pro 6 work by stefanospin7](https://github.com/stefanospin7/surface-pro-6-hackintosh-tahoe) provided a working reference. See [all contributors, upstream revisions and redistribution terms](CREDITS.md).

The patch and project tools use [GPL-2.0-only](LICENSE). Upstream components keep their own terms. The public tree contains source changes and documentation only. Firmware, compiled drivers, personal EFI files and device identities are excluded.
