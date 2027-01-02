# PocketBridge compatibility and rollback

These are development builds. A green automated run covers its named tests only. Public downloads remain on the [approved prereleases](https://github.com/hassanraza-ai/pocket_bridge/releases). See [measurements and job links](PROGRESS.md).

| Platform | Development path | Still needs verification |
|---|---|---|
| Android 8+ | Foreground camera, microphone, readings, input and playback. Android 14 emulator tests exercise pairing, TLS, reconnect and generated media. Optional local biometric confirmation needs Android 11+. | Real Android versions, USB cable, camera cadence, stylus, sensor quality, battery and heat. |
| Ubuntu and Debian x86-64 and ARM64 | [GTK desktop](DESKTOP.md) in the test DEB. PulseAudio or PipeWire-Pulse and v4l2loopback. [CLI](LINUX_AV.md) and browser dashboard for manual modes. | Physical desktops, ARM64 virtual devices and drivers, Wayland, actual reboot, Secure Boot where enabled, meeting sites, installed Firefox policies, OBS, 30-minute call and ten replug cycles. |
| Windows x64 | [Flutter and Rust Studio preview](workstation/TESTING.md) and compatibility receiver. Manual private adapter selection. Preinstalled OBS Virtual Camera or Unity Video Capture, a compatible VB-Audio cable and optional pointer control. | Windows 11 client, real installed drivers, audio routing, latency, sleep, desktop permission and conferencing checks. Windows Server CI does not validate Windows 11 devices. |
| macOS and iOS | Intel and Apple silicon Flutter and Rust Studio previews with the compatibility terminal receiver, plus the ARM64 iOS Simulator build and iPhone source. | Signing and real app and device compatibility. No notarized Mac app or signed iPhone installer. |

## Windows setup preview

For the new [Studio preview](workstation/TESTING.md), open the Flutter app, select optional outputs and choose the desktop interface. The following console instructions apply to the earlier public release and the bundled Compatibility receiver.

Use the console on a trusted private network. With the phone supplying USB tethering, select the PC address on that adapter. Automatic tether discovery and GTK currently target Linux. The Windows build accepts `PocketBridge.exe --list-devices` to inspect recognized endpoints. It looks for the default friendly names of registered [pyvirtualcam backends](https://github.com/letmaik/pyvirtualcam) and stereo VB-Audio playback endpoints that accept 48 kHz samples. Renamed devices and unsupported formats may be absent. The discovery list is a hint, and a registration can be stale.

Select a camera number only if you want to send video to that virtual camera. Stop other producers first. Select and confirm the playback side of a virtual cable for the microphone, then choose its matching recording side in your call. A wrong output can expose your audio. Skip either prompt to leave it disabled. The touchpad requires a second approval in the dashboard. Stop and restart if devices change. This preview does not distribute or install a Windows driver. Use only preinstalled, approved drivers.

## Before installing or reverting

1. Keep a copy of the previously tested pair and its checksums. Verify the SHA256SUMS file against the binaries and compare the revision in TEST-MANIFEST.json with the successful workflow. A checksum alone does not authenticate a publisher.
2. Stop both endpoints. Turn off optional startup and forget saved pairings on both sides before switching versions, especially across key storage changes. Preserve unrelated app preferences and shared device packages.
3. On Linux follow [pairing and removal](DESKTOP.md#pairing-and-removal). Remove only the test DEB before reinstalling the previous approved package. On Windows uninstall the preview under Installed apps. A portable executable can be removed after closing it.
4. Android test builds use temporary signing keys. A fresh installation may be necessary and removes app data. Reinstall the matching earlier APK and pair again. Recheck camera, microphone and internet before resuming a call.

## Distribution gates

Keep the source SHA, workflow run, build dependency lists, platform versions, checksums, limitations and rollback target together. Verify the intended signing certificate and retained signing keys through the maintainer's approved process. Test an upgrade from an actual signed predecessor before promising in-place updates. Rehearse the [download verifier](.github/workflows/verify-downloads.yml) against the approved page. A real release, signing identity, public link change or OS login experiment requires separate approval. Publishing is a separate approved step. No automated test changes login security.
