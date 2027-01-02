# PocketBridge Studio

Studio is an opt-in preview of the Flutter interface and Rust device logic. The public Android app and Linux receiver remain on the existing release. Studio uses the same transport and permissions. You can try either side separately.

## Try the preview

Choose a successful [Studio migration run](https://github.com/hassanraza-ai/pocket_bridge/actions/workflows/studio.yml) and download its artifacts while signed in to GitHub. The artifacts expire after 14 days. Extract the downloaded ZIP first.

### Linux x86-64

1. Install the [0.5.2 Linux x86-64 DEB](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.5.2-alpha) and quit any existing PocketBridge desktop window with **Quit**. A running session keeps its current window.
2. In a new folder, extract `PocketBridge-Studio-linux-x86_64.tar.gz` and run `./studio` as your desktop user. Keep the extracted files together. The launcher starts the installed receiver and connects it to the dashboard.
3. Open **Connection options** or **Show pairing code** to continue in the native receiver. The same window handles device setup, approvals, video preview and call test results.
4. Check the activity cards. The camera rate measures frames delivered to Linux. A website can display a different rate. The microphone meter shows recent input activity. **Test my call** requires both streams and the browser test prerequisites in [DESKTOP.md](DESKTOP.md).
5. Closing the dashboard brings back the receiver. Use **Disconnect** to end a session or **Quit** to close the receiver. The normal PocketBridge launcher still works without Studio.

### Android

1. Install `PocketBridge-Studio-android.apk`. Look for **PocketBridge Studio**. The package ID ends in `.studio`, so the normal app and its saved pairing remain separate. Stop the other app's session before testing. The test key can change between runs. If Android rejects a Studio upgrade, uninstall only the previous Studio app and pair it again.
2. Plug in the cable and enable USB tethering. No USB debugging or ADB is needed for normal use. Pair in the native app. A new installation has no access to another app's pairing secrets.
3. While idle, tap **Open device picker**. Choose a shortcut or combine individual devices. Tap **Apply selection**, check the native camera, audio and other options, then tap **Start sharing**. Applying choices alone never starts capture.
4. To switch tools, stop sharing without disconnecting, then reopen the picker. Drawing tablet and gamepad each run alone. Picking either replaces the previous combination. The PC may ask for approval the first time each input is used on that connection.
5. Use the existing device switches if the picker is unavailable. Background operation still uses the existing Android notification and Linux **Keep running on close** option.

## Implementation and limits

- Flutter renders responsive layouts and short transitions. The Linux microphone meter has its own listener and repaint boundary. The rest of the dashboard updates when visible state changes. Android batches switch updates and reuses unchanged shortcut backgrounds.
- Rust ABI v1 handles 17 device bits and stream freshness. Dart uses scalar FFI calls. The Android activity is private and returns a selection through a platform channel. Kotlin validates the mask again before changing native switches.
- The GTK host owns the single receiver. It sends an allowlist of status fields to Flutter over a child pipe at most five times per second. The dashboard receives no QR codes, keys, file contents, coordinates, camera frames or raw audio. Consent stays in the native window. An unresponsive dashboard cannot block the receiver's telemetry writes.
- The preview targets Android and Linux x86-64. The Linux host depends on the 0.5.2 GTK interface. Windows, Apple platforms and Linux ARM builds retain their existing interfaces. Transport, media codecs, input delivery, device drivers and permission lifetimes have not migrated to Rust.

## Build and test

The [workflow](.github/workflows/studio.yml) pins the Flutter version and stages generated platform runners in a temporary directory. It overlays the native Android sources, adds the private Flutter activity and compiles the Rust library for each packaged CPU. Release-mode Android previews use a temporary test signature. The Linux job verifies the DEB digest before installation.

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

[Studio run 53270320050](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53270320050) passed three Rust tests, three Python bridge tests, static analysis and five Flutter tests. The Linux x86-64 build exchanged telemetry with the installed receiver under Xvfb. An Android 14 emulator applied and reopened the mic and controls combination, then switched to drawing tablet and reopened it. This tests selection and restoration before sharing.

The separate [native regression run](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53269373546) exercised pairing, streaming and reconnection. Browser tests with synthetic media at 1280 × 720 averaged 29.99 fps on PipeWire and 30.04 fps on PulseAudio over 20 seconds each. Both detected sound in 200 of 200 probes. These results cover the existing receiver and virtual devices. Physical phone performance, battery drain, and frame pacing with both Studio screens in use still need measurement.

## Next validation steps

Compare the two interfaces on the same devices. Check a single pairing through mic-only, call, mouse and keyboard, drawing tablet, then gamepad. Test Cancel and denial, close and reopen, session expiry and cable removal. Measure frame pacing, input latency, audio gaps and temperature during a tethered call before moving media or session ownership. See the [migration sequence](STACK.md) and [hardware checklist](HARDWARE.md).
