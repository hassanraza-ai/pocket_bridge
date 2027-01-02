## PocketBridge v0.5.0-alpha

For supervised testing. Use the **Android APK and Linux DEB** together for one-scan pairing, USB internet and system-wide call devices. This prerelease has automated coverage. Physical phones, real data plans, long calls, virtual driver compatibility and accessories still need testing.

### Connect Android to Linux

1. Verify the checksums. Use the DEB for your processor. Linux needs glibc 2.35+, GTK 3 and Python 3.10+. The DEB conflicts with the original PocketBridge alpha package.
2. Install **PocketBridge USB Test** on Android 8+. This is a debug APK with a temporary signing key. A different key may require uninstalling the old test app and losing its pairing.
3. Enable USB tethering. Open PocketBridge from the Linux applications menu. Review **Set up devices** if needed. Scan the native QR, choose devices and tap **Start sharing**. Compare the six digits and approve on Linux. There is no code to type in this mode. USB debugging and ADB are unnecessary.
4. Select PocketBridge in the call app. The camera target is 720p30. Use **Test my call** to check the browser. Keep the phone app visible and stop sharing when done.

### Other downloads

- **Linux AppImage, Windows x64 and macOS** use the terminal and browser dashboard. Choose a private adapter and enter the separate code after scanning. Windows includes both the per-user installer and the standalone executable. Windows builds are unsigned. Mac builds lack Developer ID signing and notarization. Keep platform protections on. No third-party drivers are bundled.
- **iOS Simulator ZIP** is for Xcode on Apple silicon. Physical iPhones require your own signing setup. This ZIP cannot be installed on a phone.

### What changed

The native Linux and Android pair adds automatic call diagnostics, phone-assisted BLE discovery and supported battery reads, Bluetooth audio output, Android 16+ hotspot reporting, document camera controls, a view-only extended Sway monitor, selected file and text transfers, slide and media keys, desk view and opt-in trusted Wi-Fi. Android retains control over its radios. Input and other sensitive functions require approval.

[Installation](https://github.com/hassanraza-ai/pocket_bridge/blob/main/docs/README.md) · [Test evidence](https://github.com/hassanraza-ai/pocket_bridge/blob/main/PROGRESS.md) · [Radio limits](https://github.com/hassanraza-ai/pocket_bridge/blob/main/RADIOS.md) · [Permissions](https://github.com/hassanraza-ai/pocket_bridge/blob/main/SECURITY.md) · [Rollback](https://github.com/hassanraza-ai/pocket_bridge/blob/main/SUPPORT.md) · [Previous tether release](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.1.1-alpha)

See TEST-MANIFEST.json for the exact build revisions and workflows. Public filenames include the version. The APK and DEB bytes are unchanged from the tested artifacts.
