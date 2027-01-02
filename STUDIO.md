# PocketBridge Studio

**Public prerelease 0.7.0-alpha** uses a Rust receiver and Flutter interface on Linux x86-64 and ARM64. The standalone DEB runs without Python or an older PocketBridge installation. GTK 3 supplies Flutter’s Linux window and system dialogs. The matching Android APK uses Flutter, the shared Rust session library and Kotlin device adapters.

[Download the APK, Linux DEBs and SHA256SUMS](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.7.0-alpha). Use both packages from this release. Check them against SHA256SUMS before installing.

## Install the prerelease

1. Stop previous receivers. Download the DEB for your CPU. On a Debian or Ubuntu desktop with glibc 2.35 or later run `sudo apt install ./PocketBridge-0.7.0-alpha-linux-x86_64.deb` or substitute `arm64`. Review the proposed changes. The package upgrades the existing Studio DEB. Open PocketBridge from Applications as your desktop user.
2. Install the matching Android Studio APK. CI test signatures can change. An incompatible signature may require uninstalling the earlier Studio app, which removes its saved pairing. Avoid running two phone clients together.
3. Plug in the cable and enable USB tethering. Internet traffic continues to use the existing route. The normal connection needs neither ADB nor USB debugging. If using a trusted private LAN instead, select its interface on the waiting screen. A LAN invite expires after five minutes and ends after one session.
4. Scan the PC QR, choose devices and tap **Start sharing**. Approve only matching numbers on the PC. For manual entry select **Use manual code** and enter the address and separate code on Android. Automatic reconnect is optional on USB. It returns to standby with no devices sharing.
5. For a camera, open **Connection & device settings** before sharing. Review the Linux administrator prompt for optional kernel headers and v4l2loopback. An existing unrelated loopback module is left in place. Secure Boot can require manual module enrollment. The microphone uses PulseAudio or PipeWire with PulseAudio compatibility.
6. Select PocketBridge in the calling application. With both devices active, **Test my call** starts an isolated Chrome or Chromium session for a five-second camera and microphone test. Speak and move in view. The dashboard rate tracks accepted data. The browser test reports delivered frames, visual changes, frame gaps and audible signal separately.
7. **Stop sharing** leaves the connection open for up to 30 idle minutes. Choose a new tool without rescanning. Each control mode requires its own approval once per connection. Use **Revoke control**, **Forget control approvals** in standby, or **Disconnect** to withdraw access. The OS can also request permission.
8. Closing the Linux window minimizes it. Restore it from the desktop task switcher. **Quit** ends the receiver. Android background sharing still depends on the platform foreground service, notification permissions and selected tools.

## Implementation boundaries

| Area | Runtime |
| --- | --- |
| Linux | [Rust receiver](receiver/src/main.rs) with Tokio, pinned TLS, WebSockets, device pipelines, consent, transfer verification, driver setup and call checks. Flutter renders pairing, device activity, approvals, transfers and settings. |
| Android | [Flutter session](studio/lib/phone.dart), [picker](studio/lib/picker.dart) and [controls](studio/lib/controls.dart) for pointer, keyboard, pen and gamepad. Kotlin retains Android camera and monitor surfaces, protected pairing entry, scanner, biometrics, permissions, capture, transport and foreground service. The [session adapter](studio/android/SessionHost.kt) still reads state and invokes native actions from MainActivity. |
| Shared | [Rust core](studio/core/src/lib.rs) enforces selection and session transitions through Dart FFI and Android JNI. |
| Desktop integration | X11 XTest or a Wayland RemoteDesktop portal for pointer and keys. Linux uinput for tablet and gamepad. Sway and grim for a newly created extended output. Explicit audio routing for the phone speaker. Bluetooth accessory battery and hotspot status depend on Android support. |

The desktop sends its latest snapshot through a private child pipe. It can contain pairing material, preview frames, selected readings, filenames and intentionally shared text. Do not log it. Raw microphone audio, file contents, saved pairing keys and privileged handles stay with the receiver. Disconnect before handing the device to another person.

The previous Python receiver remains in the repository for browser clients, other platforms and reference tests. The Linux and Android Studio build uses Python for staging and QA only.

## Windows and macOS Studio test builds

[Native build and test results](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53345335587) · [Install and test](workstation/TESTING.md) · [Packaging workflow](.github/workflows/workstation.yml)

The 0.8 development builds cover Windows x64, Intel macOS and Apple silicon. The Flutter dashboard uses a private pipe to a Rust receiver and loads the shared Rust session library. Select the computer's private address for USB tethering or trusted Wi-Fi. One-scan pairing requires matching numbers. Stop sharing returns to standby. Disconnect ends access.

The optional Compatibility tool retains the earlier command line, browser dashboard and direct ADB mode. Virtual camera and Windows cable output also use its bundled Python adapters. No separate Python install is required. The Mac app has an ad hoc development signature and lacks notarization. Windows packages are unsigned. Website downloads remain on the existing public releases.

All three packaged receivers passed loopback checks for TLS pinning, pairing, replay rejection, tool switches, synthetic 720p JPEG preview, PCM metering, media cleanup, input refusal, radio commands and text transfer. Flutter startup and the packaged compatibility dashboard were tested. Windows also passed clean installation, reinstallation and removal with a user file preserved. Physical USB, actual camera and audio drivers, OS accessibility grants, sustained performance and meeting app compatibility still require hardware testing.


## Verification

- [Studio build](.github/workflows/studio.yml) stages Flutter in a temporary directory, tests Rust, JNI and Flutter widgets, builds both DEBs and the Android APK, checks package contents, installs on clean runners and tests the APK on Android 14. The emulator uses an isolated ADB reverse tunnel for testing.
- [Receiver parity](.github/workflows/rust-receiver.yml) exercises WebSocket sessions, packet validation, X11 input, transfer checks and pairing through a virtual phone network.
- [Virtual call](.github/workflows/receiver-av.yml) sends synthetic 720p frames and a test signal through the Rust binary to a virtual camera and microphone on PulseAudio and PipeWire.
- [Hardware checklist](HARDWARE.md) covers physical USB discovery, reconnect, camera pacing, microphone quality, platform permissions, battery and thermal behavior. A virtual test cannot establish these results for a particular device.

For Flutter widget tests on Linux, install the Flutter version from the workflow and the Linux build prerequisites. Use a fresh staging directory outside the repository.

```sh
cargo build --release --manifest-path studio/core/Cargo.toml
root="$PWD"
app="$(mktemp -d)/pocketbridge"
flutter create --no-pub --org ai.hassanraza --project-name pocketbridge --platforms=linux,android "$app"
python3 studio/prepare.py "$app"
cd "$app"
flutter pub get
flutter analyze
PB_TEST_CORE="$root/studio/core/target/release/libpocket_core.so" flutter test
```

