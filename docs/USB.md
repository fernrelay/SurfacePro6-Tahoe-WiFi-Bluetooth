# Test on a separate USB drive

[Overview](../README.md) · [简体中文](USB.zh-CN.md) · [Build and diagnostics](S2.md) · [S4 field test](S4.md)

This is a **wireless-only change** for a Surface Pro 6 that can already boot Tahoe 26.7.5. The driver calls private macOS interfaces. The Darwin range below is a loader filter. Only **25G450** was tested. A different software update may have a different interface.

## 1. Prepare a way back

- Confirm the hardware IDs. The Wi-Fi device is PCIe `11ab:2b38`, the Bluetooth device is USB `1286:204c`. Disconnect any external Bluetooth radio while checking.
- Keep your known-good internal boot path intact. Back up your EFI privately. Use a **separate, already bootable** USB copy of your own configuration. Confirm this copy boots the installed OS once before editing it. Keep a second copy of that working folder off the test USB.
- Keep your existing FileVault and security settings. Have the recovery key available privately if you use FileVault. Have a wired input device ready if you normally rely on Bluetooth.
- The project does not supply an EFI, a USB map or machine identifiers. Never paste another machine’s PlatformInfo or share yours publicly.

## 2. Edit only the test copy

This guide uses S4. Enable one Wi-Fi driver at a time. For [S3](S3.md), use `out/S3/SP6W3.kext`, `BundlePath = SP6W3.kext` and `--variant s3` for both the build and the audit. Expect `Driver  S3` after boot.

First build [S4](../README.md). On the USB, place `SP6W4.kext` from `out/S4/` and the **RELEASE** copy of `BlueToolFixup.kext` from [BrcmPatchRAM 2.7.2](https://github.com/acidanthera/BrcmPatchRAM/releases/tag/2.7.2) in `EFI/OC/Kexts/`. Avoid duplicate entries if the plugin is already present.

1. In `EFI/OC/config.plist` under `Kernel → Add`, keep [Lilu 1.7.2](https://github.com/acidanthera/Lilu/releases/tag/1.7.2) before BlueToolFixup. The test machine used [USBToolBox 1.2.0](https://github.com/USBToolBox/kext/releases/tag/1.2.0) followed by its own `UTBMap.kext`. Check your own map exposes the internal Bluetooth port. A different working mapping method is fine.
2. Disable old `MarvellW8897Kext.kext`, earlier AirportMarvell bundles and conflicting Wi-Fi entries on this copy. Disable any helper that reserves the Marvell Bluetooth controller for a USB dongle before relying on the internal controller. The test used no Realtek dongle firmware. Quit the separate Surface WiFi app during this test.
3. Add these two entries in the order shown. For both set `Enabled = true`, `Arch = x86_64`, `PlistPath = Contents/Info.plist`, `MinKernel = 25.0.0`, `MaxKernel = 25.99.99`.

| BundlePath | ExecutablePath |
| --- | --- |
| `SP6W4.kext` | `Contents/MacOS/AirportMarvell` |
| `BlueToolFixup.kext` | `Contents/MacOS/BlueToolFixup` |

4. Under `NVRAM → Add → 7C436110-AB2A-4BBB-A880-FE41995C9F82 → boot-args`, retain your other arguments. The test setup included each of the following once, separated from existing options by a space. Review any conflicting transport override first.

```text
-btlfxboardid bt-transport-override=0
```

OpenCore may keep existing NVRAM values. These settings can outlive a USB boot. Record the prior settings and review the active values locally if they disagree. Avoid a blanket NVRAM reset.

## 3. Check the test copy locally

Run the first command from this repository on the build machine. Replace both sample paths with those of the **USB copy**. Use `ocvalidate` from the same [OpenCore release](https://github.com/acidanthera/OpenCorePkg/releases/tag/1.0.8) as your loader.

```sh
python3 tools/audit.py --variant s4 "/path/to/EFI/OC"
ocvalidate "/path/to/EFI/OC/config.plist"
```

`audit.py` compares the enabled provider, Lilu ordering, exact S4 and BlueToolFixup executable hashes, S4 metadata and selected Bluetooth arguments. It expects the reference filenames and versions. Exit codes are `0` for a match, `1` for differences and `2` for an unreadable or incomplete copy. Review differences before testing. Neither check verifies the physical USB map, live NVRAM, full boot compatibility or actual radio operation.

## 4. Boot and verify

1. Save work and shut down. Insert the test USB, hold Volume Down and press Power. Release Volume Down when the Surface logo appears. Select the **installed macOS** if the picker appears. Do not start an installer.
2. In System Settings → Wi-Fi, open Other Networks and join your own network. Open a fresh web page. On macOS, from this repository, run the following as your normal user.

```sh
bash tools/check
```

3. Check `Driver  S4`, the Wi-Fi interface and IPv4 route. The test machine reported `en2`. The number is assigned locally. VPNs, IPv6-only networks and additional adapters can change the route output.
4. Verify `Marvell USB 1286:204c  1`, `BlueToolFixup  1`, `Bluetooth  on` and `USB transport  1`. With this plugin, System Information can label the controller `THIRD_PARTY_DONGLE`. Inspect the USB device ID too. Pair the headphones, leave the Bluetooth pane, try local audio and then online video. Check reconnect after returning the earbuds to the case.
5. Check input, battery, a complete shutdown and a second cold boot from the USB. Verify Wi-Fi rejoins without the separate app. Keep this USB for testing. No step automatically promotes it to the internal EFI.

## If something goes wrong

| Symptom | What to check |
| --- | --- |
| Stuck at the progress bar or panic | Stop repeating the failing boot. After shutdown, remove the USB and boot from the known-good internal configuration. Restore the previous test copy offline. |
| Menu appears but no networks | Check the S4 marker, service, requests, submitted records and completions. Confirm only one driver claims the device. |
| S4 interruption | Compare disconnects, completed links, group updates and failures before and after. Note any manual reconnect. Zero requests means no observed update in this interval. [S4 results](S4.md) |
| S3 disconnects and reconnects | Compare firmware loss and completed link counts. Record whether you selected a network. Keep a fallback connection. [Test report](S3.md) |
| S2 drops the selected network but Wi-Fi stays on | Run `bash tools/check` while disconnected if convenient. Select the network again. This restored service on the test device. Check the link counter again and note whether this followed sleep, a scan or active use. Keep a fallback for critical work. |
| IPv4 without a working page | Check the route, VPN and DNS independently. A driver counter cannot prove Internet access. |
| Bluetooth switch works but no devices appear | Check the actual USB ID, port map, USB transport, Lilu order, BlueToolFixup and active boot arguments. |
| Headphones show connected but sound stops on the Bluetooth page | On S2 a downloaded track also went silent on entering Bluetooth from General. Returning to General restored it. Leave the Bluetooth pane after pairing. The comparison does not separate discovery activity, interference and audio routing. |

If you report a fault, include the hardware model, OS build, the redacted status output and the last working step. Avoid sharing original plists or raw diagnostic logs.
