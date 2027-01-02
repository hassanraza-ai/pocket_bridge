# PocketBridge Studio

Studio 0.6.0-alpha includes the Flutter desktop, Rust-backed receiver, GTK controls and setup helpers in one DEB. No previous PocketBridge installation or Flutter SDK is required.

## Try the preview

Download the [Android APK and one Linux DEB](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.6.0-alpha). Check the downloaded files with the release SHA256SUMS before installing.

### Linux x86-64 and ARM64

1. Quit running receivers. From your downloads directory, run `uname -m`. For `x86_64`, run `sudo apt install ./PocketBridge-0.6.0-alpha-linux-x86_64.deb`. For `aarch64`, use `sudo apt install ./PocketBridge-0.6.0-alpha-linux-arm64.deb`. APT installs system dependencies and upgrades an existing 0.5.2 test DEB in place. Review any proposed removals before proceeding.
2. Open PocketBridge from Applications or run `pocketbridge-desktop` as the desktop user. Open **Connection & device settings** to review optional system camera and microphone setup. You can also start the GTK fallback with `pocketbridge-classic` when Studio is closed.
3. Scan the pairing QR in Studio and compare the number shown on both devices. Only approve a matching request. Use **Connection & device settings** for setup and the dashboard for tool approvals. Open **Native controls** for troubleshooting.
4. Check the activity cards. The camera rate measures frames delivered to Linux. A website can display a different rate. The microphone meter shows recent input activity. **Test my call** requires both streams and the browser test prerequisites in [DESKTOP.md](DESKTOP.md).
5. Closing the dashboard brings back the receiver. Use **Disconnect** to end a session or **Quit** to close the receiver. The normal PocketBridge launcher still works without Studio.

### Android

1. Install `PocketBridge-0.6.0-alpha-android.apk`. Look for **PocketBridge Studio**. The package ID ends in `.studio`, so the normal app and its saved pairing remain separate. Stop the other app's session before testing. The test key can change between runs. If Android rejects a Studio upgrade, uninstall only the previous Studio app and pair it again.
2. Plug in the cable and enable USB tethering. No USB debugging or ADB is needed for normal use. Pair in the native app. A new installation has no access to another app's pairing secrets.
3. From **Link your computer**, choose **Scan computer QR**. Use **Open device picker** to combine devices or apply a shortcut. Check camera, file and background options, then tap **Start sharing**. Applying choices alone never starts capture. Manual pairing accepts the desktop address and code in Android dialogs.
4. To switch tools, stop sharing without disconnecting, then reopen the picker. Drawing tablet and gamepad each run alone. Picking either replaces the previous combination. The PC may ask for approval the first time each input is used on that connection.
5. **Use native controls** returns to the classic interface until you reopen the app. Background sharing still requires the Android notification. The Linux **Keep running on close** setting applies to the receiver window.

## Implementation and limits

| Area | Flutter | Platform responsibility |
| --- | --- | --- |
| Android setup | Connection screen, trust and background settings, picker, tool options | Android scanner, manual entry dialogs, biometrics and OS permission prompts |
| Android live session | Status, session controls, slides, media keys, playback, documents, desk view, radio and transfer commands | Kotlin handles capture, file and OS dialogs, touchpad, keyboard input, gamepad, pen, camera and monitor surfaces |
| Linux | Pairing QR, comparison, access requests, preview, sensors, call test, transfers, Bluetooth accessories, hotspot status, display selection and settings | GTK adapter, security confirmations, file choosers, installer, compositor portals and service lifecycle |

### Session lifetime

Each socket has its own Rust state. Successful manual pairing enters streaming. Automatic reconnect enters standby with nothing shared. Stopping a tool drains the old inputs and awaits acknowledgement before standby. A new selection resumes on the same socket. The Android acknowledgement timeout is 10 seconds and standby expires after 30 minutes. Closing a session makes its Rust state terminal. Platform code handles authentication, transport, timers, held input cleanup and device grants.

Linux checks each displayed request revision against the native controls before invoking an action. Replacing an approval request invalidates older clicks. Android sends versioned commands to its existing activity.

### Local data

The private child pipe now carries the pairing QR, comparison or manual code, reduced JPEG preview, device labels, shared readings, file status and diagnostic text needed to render the desktop. Treat it as sensitive. Never log or persist the payload. Flutter evicts cached pairing and preview images when replaced or removed. Only the latest unsent snapshot is queued. The preview updates at most five times per second independently of the webcam. Raw audio, file bytes, saved pairing keys and native approval handles stay outside this pipe.

Android keeps pairing input in protected native dialogs. Flutter sees selections, live status and text the user enters for a transfer. Only explicit actions submit a transfer.

Studio targets Android and Linux x86-64 and ARM64. Windows and Apple builds retain their existing interfaces.

## Build and test

The [workflow](.github/workflows/studio.yml) stages Flutter runners and overlays Android sources in a temporary directory. It builds optimized Android code with a temporary test signature. On Linux it extracts a disposable source tree, applies [the receiver adapter](studio/receiver.py), runs session tests and freezes the receiver with its Rust library. Each DEB is installed on a runner without a previous PocketBridge installation. The workflow launches the installed desktop and receiver under Xvfb. Both staging scripts check source anchors, so changes to native entry points need corresponding adapter updates.

Run the platform-independent checks from the repository root with Rust and Python 3.10 or newer.

```sh
cargo test --manifest-path studio/core/Cargo.toml
python3 -B studio/qa/test_host.py
```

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

## Verified preview

[Studio run 53274454426](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53274454426) passed five Rust tests, four host tests, seven Flutter tests, 15 receiver tests and a 50-cycle JNI replay. Linux launched under Xvfb. The Android 14 emulator restored the mic and controls selection, switched to drawing tablet, and connected the built APK to a Rust-backed receiver with virtual outputs. Battery readings stopped in standby, resumed over the same socket and cleared on disconnect. This test used manual pairing and an emulator-only ADB tunnel. Physical tethering, camera performance, sensor accuracy and battery consumption still need hardware validation.

The separate [native regression run](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53269373546) exercised pairing, streaming and reconnection. Browser tests with synthetic media at 1280 × 720 averaged 29.99 fps on PipeWire and 30.04 fps on PulseAudio over 20 seconds each. Both detected sound in 200 of 200 probes. These results cover the existing receiver and virtual devices. Physical phone performance, battery drain, and frame pacing with both Studio screens in use still need measurement.

## Next validation steps

Compare the two interfaces on the same devices. Check a single pairing through mic-only, call, mouse and keyboard, drawing tablet, then gamepad. Test Cancel and denial, close and reopen, session expiry and cable removal. Measure frame pacing, input latency, audio gaps and temperature during a tethered call before promoting the preview. See the [migration sequence](STACK.md) and [hardware checklist](HARDWARE.md).
