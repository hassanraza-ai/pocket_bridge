## Standalone Studio for Linux and Android

The Linux DEB now contains the Flutter dashboard, Rust session library and receiver, GTK fallback and setup helpers. Install one DEB directly on Ubuntu or Debian. No previous PocketBridge installation is required.

1. Quit any running PocketBridge receiver. Use `uname -m` to select a package.
2. From Downloads, run the command for your CPU.
   - x86_64 — `sudo apt install ./PocketBridge-0.6.0-alpha-linux-x86_64.deb`
   - aarch64 — `sudo apt install ./PocketBridge-0.6.0-alpha-linux-arm64.deb`
3. Start PocketBridge from Applications or run `pocketbridge-desktop`. The old test DEB upgrades in place. APT may install additional system libraries. Use **Connection & device settings** for optional webcam and microphone setup.
4. Install `PocketBridge-0.6.0-alpha-android.apk` on Android 8 or newer. Open **PocketBridge Studio**. The USB Test app can remain installed. A different temporary Studio signing key can require removing an earlier Studio APK and pairing again.
5. Enable USB tethering, scan the desktop QR and select devices. Compare the digits before approving. Stop sharing to switch tools on the same connection. Disconnect to end access.

This is an experimental prerelease. [Virtual tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53300073480) cover both clean Linux installs and an Android 14 emulator session. Physical devices, drivers and carrier tethering still need testing. The APK uses a temporary test signature. Check files against SHA256SUMS before installation. Other platforms remain on their existing releases.
