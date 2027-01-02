## Test PocketBridge Studio on Linux and Android

Install the matching Android APK and one Linux DEB from this release. Check your downloads against SHA256SUMS. Use `uname -m` to choose x86-64 for `x86_64` or ARM64 for `aarch64`.

- The standalone Linux DEB includes the Rust receiver and Flutter dashboard. No Python runtime or previous PocketBridge installation is required. GTK 3 provides the Linux window and system dialogs.
- Close earlier receivers. From your download folder, run `sudo apt install ./PocketBridge-0.7.0-alpha-linux-x86_64.deb` or substitute `arm64`. Review APT’s proposed changes.
- The Android APK uses a test signing key. If Android rejects the upgrade, uninstall the previous Studio app and pair again. This removes its saved pairing.
- Enable USB tethering and scan the desktop QR. Compare both numbers before approving. Stop sharing to switch tools without scanning again. Use Disconnect to end the session.
- For a virtual webcam, open Connection & device settings before sharing. Driver setup may require kernel headers, administrator approval or Secure Boot enrollment.

[Setup guide](https://github.com/hassanraza-ai/pocket_bridge/blob/main/STUDIO.md) · [Matched builds and emulator tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53305178217) · [Virtual call tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53305271010)

Synthetic 720p tests reached 30 distinct fps with sound on both PipeWire and PulseAudio. Physical phone and USB performance still need testing. Windows, AppImage and Apple packages remain on their previous releases.
