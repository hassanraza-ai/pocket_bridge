# PocketBridge v0.1.0-alpha

This test release connects a foreground Android phone to a Linux or Windows PC. Physical testing is still pending.

| Platform | Choose a file |
|---|---|
| Android 8+ | [APK](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/PocketBridge-0.1.0-alpha-android.apk) |
| Linux x86-64 | [AppImage](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/PocketBridge-0.1.0-alpha-linux-x86_64.AppImage) · [Debian package](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/PocketBridge-0.1.0-alpha-linux-x86_64.deb) |
| Windows x64 | [Installer](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/PocketBridge-0.1.0-alpha-windows-x64-setup.exe) · [Portable EXE](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/PocketBridge-0.1.0-alpha-windows-x64.exe) |

[SHA-256 checksums](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.0-alpha/SHA256SUMS) · [Release notes](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.1.0-alpha)

## Installation

- **Android** — The APK is signed with a temporary alpha certificate. If the next release uses another key, uninstall this version first.
- **Windows** — Run the per-user installer or the portable application. Both files are unsigned. Confirm their checksums against the release before running them.
- **Linux** — Use a compatible x86-64 system with glibc 2.35 or newer. Install the DEB with your package manager and launch `pocketbridge`. To run the AppImage instead, use the following commands.

```sh
chmod +x PocketBridge-0.1.0-alpha-linux-x86_64.AppImage
./PocketBridge-0.1.0-alpha-linux-x86_64.AppImage
```

If FUSE is unavailable, add `--appimage-extract-and-run`.

## First connection

1. Enable Android USB tethering or join the same trusted Wi-Fi network. Check your PC can still reach the internet.
2. Start the receiver and choose the PC's tether or Wi-Fi address. Leave optional adapters disabled for a first preview. Keep the terminal open.
3. Scan the desktop QR inside PocketBridge for Android. Enter the separate one-use code. Choose devices and start sharing. Keep the app in the foreground.
4. Choose **Stop sharing** on either device before exiting the receiver with Ctrl+C. Closing the dashboard alone can leave capture running.

[Virtual camera and microphone setup](https://github.com/hassanraza-ai/pocket_bridge#make-devices-available-to-other-apps) · [Hardware test sheet](https://github.com/hassanraza-ai/pocket_bridge/blob/main/HARDWARE.md) · [Security](https://github.com/hassanraza-ai/pocket_bridge/blob/main/SECURITY.md)

Optional drivers require separate setup. Browser-only features use a trusted HTTPS certificate and the receiver's command-line options. The native quick start uses a temporary pinned certificate.
