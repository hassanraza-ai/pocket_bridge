# PocketBridge downloads

## USB tethering downloads · v0.1.1-alpha

| Platform | Automatic USB tethering |
|---|---|
| Android 8+ | [Download APK](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/PocketBridge-USB-test-android.apk) |
| Linux x86-64, glibc 2.35+ | [Download DEB](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/PocketBridge-USB-test-linux-x86_64.deb) |

[SHA-256 checksums](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/SHA256SUMS) · [Release notes](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.1.1-alpha) · [Setup and reconnection](https://github.com/hassanraza-ai/pocket_bridge/blob/main/TETHER.md)

Install **PocketBridge USB Test** on Android. The debug APK uses a temporary signing key. If an older USB Test build has a different key, remove that test app first. The original Android alpha can stay installed.

The new DEB conflicts with the old Linux package. Stop the previous receiver and follow the [extraction instructions](https://github.com/hassanraza-ai/pocket_bridge/blob/main/TETHER.md) to keep both versions. If you install the new DEB, launch **PocketBridge USB Tether** or run `pocketbridge --tether --open-dashboard`.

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
3. Scan the desktop QR inside PocketBridge for Android. Enter the separate one-use code. Choose devices and start sharing. Keep the app in the foreground.
4. Choose **Stop sharing** on either device before exiting the receiver with Ctrl+C. Closing the dashboard alone can leave capture running.

[Virtual camera and microphone setup](https://github.com/hassanraza-ai/pocket_bridge#make-devices-available-to-other-apps) · [Hardware test sheet](https://github.com/hassanraza-ai/pocket_bridge/blob/main/HARDWARE.md) · [Security](https://github.com/hassanraza-ai/pocket_bridge/blob/main/SECURITY.md)

Optional drivers require separate setup. Browser-only features use a trusted HTTPS certificate and the receiver's command-line options. The native quick start uses a temporary pinned certificate.
