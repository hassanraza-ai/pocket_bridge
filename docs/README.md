# PocketBridge downloads

## Android and Linux DEB · v0.7.0-alpha

[Download website](https://hassanraza-ai.github.io/pocket_bridge/) · [Setup and troubleshooting](https://github.com/hassanraza-ai/pocket_bridge/blob/main/STUDIO.md) · [Automated evidence](https://github.com/hassanraza-ai/pocket_bridge/blob/main/PROGRESS.md)

| Platform | Download | Pairing |
|---|---|---|
| Android 8+ | [APK](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.7.0-alpha/PocketBridge-0.7.0-alpha-android.apk) | Optional background sharing |
| Linux x86-64 | [Desktop DEB](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.7.0-alpha/PocketBridge-0.7.0-alpha-linux-x86_64.deb) · [AppImage](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/PocketBridge-0.5.0-alpha-linux-x86_64.AppImage) | One scan in Studio, manual in dashboard |
| Linux ARM64 | [Desktop DEB](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.7.0-alpha/PocketBridge-0.7.0-alpha-linux-arm64.deb) · [AppImage](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/PocketBridge-0.5.0-alpha-linux-arm64.AppImage) | One scan in Studio, manual in dashboard |
| Windows x64 | [Installer](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/PocketBridge-0.5.0-alpha-windows-x64-setup.exe) · [Portable EXE](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/PocketBridge-0.5.0-alpha-windows-x64.exe) | Manual |
| macOS | [Apple silicon](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/PocketBridge-0.5.0-alpha-macos-arm64.tar.gz) · [Intel](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/PocketBridge-0.5.0-alpha-macos-x86_64.tar.gz) | Manual, terminal receiver |
| Xcode on Apple silicon | [iOS Simulator ZIP](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/PocketBridge-0.5.0-alpha-ios-simulator-arm64.zip) | Development only, no physical iPhone installer |

[Android and DEB checksums](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.7.0-alpha/SHA256SUMS) · [Android and DEB manifest](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.7.0-alpha/TEST-MANIFEST.json) · [Release notes](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.7.0-alpha) · [Previous releases](https://github.com/hassanraza-ai/pocket_bridge/releases)

AppImages, Windows and Apple downloads use v0.5.0-alpha. [Checksums for those files](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/SHA256SUMS) · [Build manifest](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/TEST-MANIFEST.json)

Use your own devices on a private network. This prerelease has automated coverage. Physical acceptance, sustained camera speed and carrier behavior remain open. Keep your previous installers for rollback.

### Verify before installing

Download SHA256SUMS for the version of each file. Check the complete file name and hash for each downloaded package. Use `sha256sum -c --ignore-missing SHA256SUMS` on Linux, `shasum -a 256 <file>` on macOS or `Get-FileHash <file> -Algorithm SHA256` in PowerShell. A checksum alone cannot establish who signed a file.

### Android and Linux desktop

1. Install **PocketBridge Studio**. This test APK uses a temporary signature. If a previous Studio installation has a different key, remove only Studio and pair again. Revoke temporary APK installation permissions after use.
2. On Ubuntu or Debian, use `uname -m` to select x86-64 for `x86_64` or ARM64 for `aarch64`. Use the matching DEB with glibc 2.35+ and GTK 3. No Python runtime or older PocketBridge installation is required. Quit any running receivers first. The DEB conflicts with the original alpha package. Review changes in APT before proceeding.
3. Enable **USB tethering** in Android settings. Launch **PocketBridge** from Applications. Choose **Connection & device settings** → **Install virtual camera** if needed. Approve driver installation only after reviewing the prompt.
4. Scan the QR with the phone app. Select Camera and Microphone, tap **Start sharing** and compare the six digits. Approve on Linux if they match. Choose PocketBridge in your call app. Use **Test my call** for a separate browser check.
5. On Android tap **Stop sharing** and pick another tool without a new scan. For Home or Back, turn on **Keep sharing in background** before starting and allow notifications. The app disconnects after 30 idle minutes or when you choose **Disconnect**. Approve each input mode once per connection. For the tablet or gamepad confirm any Linux system prompt.
6. Use **Disconnect** on the phone or **Stop and disconnect** on Linux when finished. Close minimizes the connected PC window by default. Use **Quit** to exit. Optional USB reconnect starts idle. [More modes and Trusted Wi-Fi](https://github.com/hassanraza-ai/pocket_bridge/blob/main/DESKTOP.md) · [Radio capabilities](https://github.com/hassanraza-ai/pocket_bridge/blob/main/RADIOS.md)

### Dashboard receivers

- **Windows x64** — Choose either the per-user installer or portable executable. These builds are unsigned. The [Windows guide](https://github.com/hassanraza-ai/pocket_bridge/blob/main/SUPPORT.md#windows-setup-preview) covers preinstalled camera and audio adapters.
- **Linux AppImage** — Make your verified file executable, then launch it from a terminal. For example, use `chmod +x PocketBridge-0.5.0-alpha-linux-x86_64.AppImage` and `./PocketBridge-0.5.0-alpha-linux-x86_64.AppImage`. Use the ARM64 name on aarch64. Add `--appimage-extract-and-run` when FUSE is unavailable.
- **macOS** — Extract the matching archive into a new directory. In Terminal, run `./PocketBridge/PocketBridge` from that directory. The builds are experimental and lack Developer ID signing and notarization. If macOS blocks execution, leave its protections on and use the [source instructions](https://github.com/hassanraza-ai/pocket_bridge#try-the-preview-from-source).

Choose the computer's private USB or Wi-Fi address. Scan the dashboard QR and type its separate one-use code in the phone app. Choose devices and tap **Start sharing**. The native Linux window is required for one-scan approval, Android radio controls and the other desktop-specific features. A browser preview by itself does not create a camera or microphone for other applications. Keep the terminal and phone app open. Stop sharing and use Ctrl+C to end the receiver.

### iOS development

The simulator package contains an ARM64 .app for Xcode Simulator. Use the [iPhone source guide](https://github.com/hassanraza-ai/pocket_bridge/blob/main/ios/README.md) for device signing. Simulator builds cannot be installed on physical iPhones.

---

## Earlier downloads for rollback

## USB tethering downloads · v0.1.1-alpha

| Platform | Automatic USB tethering |
|---|---|
| Android 8+ | [Download APK](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/PocketBridge-USB-test-android.apk) |
| Linux x86-64, glibc 2.35+ | [Download DEB](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/PocketBridge-USB-test-linux-x86_64.deb) |

[SHA-256 checksums](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/SHA256SUMS) · [Release notes](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.1.1-alpha) · [Setup and reconnection](https://github.com/hassanraza-ai/pocket_bridge/blob/main/TETHER.md)

Install **PocketBridge USB Test** on Android. The debug APK uses a temporary signing key. If an older USB Test build has a different key, remove that test app first. The original Android alpha can stay installed.

The v0.1.1 DEB conflicts with the old Linux package. Stop the previous receiver and follow the [extraction instructions](https://github.com/hassanraza-ai/pocket_bridge/blob/main/TETHER.md) to keep both versions. If you install the new DEB, launch **PocketBridge USB Tether** or run `pocketbridge --tether --open-dashboard`.

Turn on Android USB tethering. Scan the PC QR, enter the code and enable **Reconnect to this PC automatically** on a trusted computer. Select devices and tap **Start sharing**. Keep the phone app visible. No ADB or USB debugging is required. Physical testing is pending.

## Manual pairing downloads · v0.1.0-alpha

The older AppImage and Windows receivers use manual address selection. The following packages are from the previous release.

| Platform | Choose a file |
|---|---|
| Android 8+ | [APK](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/PocketBridge-0.1.0-alpha-android.apk) |
| Linux x86-64 | [AppImage](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/PocketBridge-0.1.0-alpha-linux-x86_64.AppImage) · [Debian package](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/PocketBridge-0.1.0-alpha-linux-x86_64.deb) |
| Windows x64 | [Installer](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/PocketBridge-0.1.0-alpha-windows-x64-setup.exe) · [Portable EXE](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/PocketBridge-0.1.0-alpha-windows-x64.exe) |

[SHA-256 checksums](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/SHA256SUMS) · [Release notes](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.1.0-alpha)

### Installing the older packages

- **Android** — The APK is signed with a temporary alpha certificate. If the next release uses another key, uninstall this version first.
- **Windows** — Run the per-user installer or the portable application. Both files are unsigned. Confirm their checksums against the release before running them.
- **Linux** — Use a compatible x86-64 system with glibc 2.35 or newer. Install the DEB with your package manager and launch `pocketbridge`. To run the AppImage instead, use the following commands.

```sh
chmod +x PocketBridge-0.1.0-alpha-linux-x86_64.AppImage
./PocketBridge-0.1.0-alpha-linux-x86_64.AppImage
```

If FUSE is unavailable, add `--appimage-extract-and-run`.

### First manual connection

1. Enable Android USB tethering or join the same trusted Wi-Fi network. Check your PC can still reach the internet.
2. Start the receiver and choose the PC's tether or Wi-Fi address. Leave optional adapters disabled for a first preview. Keep the terminal open.
3. Scan the desktop QR inside PocketBridge for Android. Enter the separate one-use code. Choose devices and start sharing. Keep the app visible unless your build supports background sharing and you have enabled it.
4. Choose **Stop sharing** on either device before exiting the receiver with Ctrl+C. Closing the dashboard alone can leave capture running.

[Virtual camera and microphone setup](https://github.com/hassanraza-ai/pocket_bridge#make-devices-available-to-other-apps) · [Hardware test sheet](https://github.com/hassanraza-ai/pocket_bridge/blob/main/HARDWARE.md) · [Security](https://github.com/hassanraza-ai/pocket_bridge/blob/main/SECURITY.md)

Optional drivers require separate setup. Browser-only features use a trusted HTTPS certificate and the receiver's command-line options. The native quick start uses a temporary pinned certificate.
