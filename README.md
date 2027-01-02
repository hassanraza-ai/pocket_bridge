# PocketBridge

Use a phone's camera, microphone and motion sensors on a computer over an existing USB tether or local network. No cloud relay. **Experimental developer preview.** The Python receiver supports browser clients and native [Android](android/README.md) and [iPhone](ios/README.md) client source. See [test evidence](PROGRESS.md), [phone testing checklist](HARDWARE.md) and [cross-platform plan](ROADMAP.md).

**Standalone desktop preview** · [Try PocketBridge Studio on Linux and Android](STUDIO.md). The 0.7.0-alpha prerelease pairs the Flutter Android client with a standalone Rust Linux receiver. The DEB runs without Python.

| Component | Current scope |
|---|---|
| Phone | Android and iPhone apps or an HTTPS tab targeting Android Chrome and iOS Safari. Browser support and permissions determine available features. |
| Desktop | Flutter Studio on Linux and [Windows and Mac development builds](STUDIO.md#windows-and-macos-studio-test-builds), with a separate legacy dashboard. Shows video, microphone peak and six motion axes. |
| Virtual webcam | Optional [pyvirtualcam](https://github.com/letmaik/pyvirtualcam) adapter. Requires an installed backend. |
| Virtual microphone | Optional Linux adapter using pactl and pacat via PulseAudio or pipewire-pulse. Optional stereo playback into a preinstalled virtual cable on Windows or macOS. |

Review [permissions and revocation](SECURITY.md) and [upgrading, troubleshooting and removal](OPERATIONS.md). The phone feature matrix is in [development status](PROGRESS.md).

[Compatibility and rollback](SUPPORT.md) · [Phone readings and local clients](SENSORS.md) · [Optional biometric confirmation](AUTHENTICATION.md)

[Development plan](PLAN.md) · [Product priorities](PRODUCT.md) · [Use Android as a mouse and keyboard](PERIPHERALS.md#mouse-and-keyboard)

**Android and Linux DEB · v0.7.0-alpha** · [Switch tools after one scan](DESKTOP.md#switch-tools-without-scanning-again) · [Input approval help](PERIPHERALS.md#if-the-phone-still-asks-for-approval) · [Recommended cross-platform stack](STACK.md)

## [Download PocketBridge](https://hassanraza-ai.github.io/pocket_bridge/)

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

For one-scan pairing and system-wide call devices use the Android APK and Linux DEB. The Android debug key is temporary. Reinstalling can clear saved pairing. Windows builds are unsigned and macOS builds lack notarization. See [installation and rollback](docs/README.md) and [hardware checks](HARDWARE.md).

## Linux desktop · v0.7.0-alpha

[Install and use the standalone Studio desktop](STUDIO.md). Its setup window can prepare the camera driver and audio utilities on Ubuntu and Debian after administrator approval. Scan once, compare numbers and approve on Linux. The window monitors camera and microphone health automatically. Select **Use manual code** for older clients. The desktop has its own private receiver connection.

The [Android and Linux peripheral preview](PERIPHERALS.md) offers **Microphone only**, **Camera only**, **Call**, **Mic + controls**, **Mouse & keyboard** and **Speaker**. Tap **Stop sharing** on the phone to change tools without scanning. The idle connection expires in 30 minutes. It supports a separate phone playback output, a touchpad with tap and drag, explicit text entry, gamepad and a pressure-aware drawing tablet. Approve each input mode once per connection. The desktop can set up the drawing tablet or gamepad through a system prompt. [Keep sharing in the background](DESKTOP.md#keep-sharing-in-the-background) on Android and Linux.

The browser sender in the latest source also offers **Pointer speed**, two-finger scrolling and a configurable gamepad stick dead zone. Touchpad and gamepad control require desktop consent for each session. During a PC-to-phone audio session, **Phone volume** appears on browsers that support programmatic volume changes. Playback starts muted until you tap **Enable sound**.

See the [phone radio guide](RADIOS.md) for Bluetooth accessory battery reads, headset output and Wi-Fi hotspot status. The [document camera](DESKTOP.md#document-camera) uses the rear camera and keeps audio running while a page is frozen.

The same [matched test pair](PROGRESS.md) supports an [extended monitor on Sway](DISPLAY.md), [files and selected clipboard text](DESKTOP.md#files-and-text), [slide and media controls](DESKTOP.md#slide-and-media-controls) and a [desk view](DESKTOP.md#desk-view). USB remains the default. [Trusted Wi-Fi](DESKTOP.md#trusted-wi-fi) requires an explicit choice for each session.

## Linux call preview · v0.5.2-alpha

[Set up the camera and microphone for websites and desktop apps](LINUX_AV.md). The Android preview targets 720p at 30 fps with a 480p option. On Linux, `--tether --system-devices` looks for a dedicated PocketBridge webcam and a working PulseAudio or PipeWire-Pulse session. The phone can still supply internet over USB. A desktop preview works even if the virtual devices are unavailable. See [measurements and limits](PROGRESS.md).

The current alpha uses the native Linux receiver. The earlier tethering release uses the dashboard and a separate code.

## Automatic USB tethering for Linux and Android

[Pair once and reconnect over USB tethering](DESKTOP.md#join-a-call). The test pair can share camera and sensor data while Android supplies internet through the same cable. No ADB or USB debugging is required. Enable USB tethering on Android and start sharing while the phone app is visible. You choose when to start capture.

The [optional debugging tunnel](USB.md) remains available separately. Keep older builds available for [rollback](docs/README.md#earlier-downloads-for-rollback).

## Try the preview from source

1. Enable USB tethering on the phone or join a trusted local network. Find the **PC's IPv4 address on that connection** using `ip -br addr` on Linux, `ipconfig` on Windows or Network settings on macOS. Do not use the phone's gateway address. Verify that internet access works before starting.
2. Create a Python 3.12 environment in the repository.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell use `py -3.12 -m venv .venv` and `.\.venv\Scripts\Activate.ps1`.

3. **Native Android or iPhone source** — For the pinned client, skip the manual certificate setup and use `python bridge.py --bind 192.168.42.10 --ephemeral --open-dashboard` with your actual private address. Scan the dashboard QR from the app. Alternatively, expand **Enter the pairing address manually** on the PC and enter the full address and fingerprint in the app. Use only your own trusted dashboard. The separate one-use code is never included in the copied address. The temporary certificate is valid for 24 hours. Restart and rescan to renew it. This mode does not establish browser trust. The alpha APK is listed above.

   **Browser mode** — Provide a certificate and private key in PEM format for the selected IP. The phone must trust the certificate for [camera and microphone capture](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia). For a development setup on your own devices, follow [mkcert's mobile instructions](https://github.com/FiloSottile/mkcert#mobile-devices). Substitute your PC address throughout.

```sh
mkcert -install
mkcert -cert-file pc.pem -key-file pc-key.pem 192.168.42.10
mkcert -CAROOT
```

Installing a CA grants broad trust. Only install your own CA on devices you control. Transfer only the public `rootCA.pem` from the printed directory to the phone over a trusted channel. Keep both private keys secret. Remove test CA trust after testing. If your address changes, issue a new server certificate. Do not bypass certificate warnings.

4. Run the receiver and open **http://127.0.0.1:8765** on the computer.

```sh
python bridge.py --bind 192.168.42.10 --cert pc.pem --key pc-key.pem
```

   Add `--check` to check the certificate address, key, dates, local ports and selected optional adapters before serving. The check exits with a nonzero code on failure. Run it before starting the receiver. For normal use add `--open-dashboard` to open the desktop UI automatically.

5. Scan the QR on the desktop or open its HTTPS address on the phone. The QR contains the PC address and a public certificate fingerprint in its URL fragment. The pairing code stays separate. Browsers still require certificate trust. Native clients use the scanned fingerprint. Enter the one-use code, select features and tap **Start sharing**. Keep the phone tab visible. Either side can stop sharing. Refresh the desktop page if the receiver restarts. Closing the desktop tab alone leaves the receiver running. Use Ctrl+C to exit.
6. Check that you can browse the internet on the PC during capture. If the phone cannot reach the address, check TCP 8443 on the selected private interface, local network permissions and tether isolation. Try a trusted Wi-Fi LAN if necessary. Never forward this port to the internet.

## Make devices available to other apps

- **Camera** — Install `python -m pip install -r requirements-camera.txt` in your virtual environment. Follow the [Linux call setup](LINUX_AV.md) for an exclusive capture device and manual device selection. On Windows/macOS follow pyvirtualcam's compatible OBS virtual camera setup. Leave OBS's own camera output off. Add `--camera` to the receiver command and start phone video before selecting the virtual camera in a second application.
- **Microphone on Linux** — Check that `pactl info` and `pacat --version` work in your desktop session. Add `--mic`, enable the phone microphone and select PocketBridge as the recording source. Avoid routing desktop audio to the temporary sink. The adapter removes its modules on normal disconnect.
- **Virtual cable on Windows or macOS** — Install a virtual audio loopback device of your choice. Run `python -m pip install "sounddevice>=0.5,<1"` and `python -m sounddevice`. Identify the playback side of the cable, then append `--cable N` with its numeric output ID. Confirm the printed destination before sharing. Select the recording side of that same cable in the call app. The device must accept stereo 48 kHz. Check IDs again after device changes. Selecting speakers can expose your audio and cause feedback. Do not combine this option with `--mic`.
- Combine the camera and one audio flag to test a call. Run the receiver as your normal user. If an adapter fails, check terminal diagnostics, fix the backend and restart. Preview works without drivers.

## Protocol and limits

For first-time pairing, the phone opens WSS at `/ws` and sends the 16 hex digit code as the first text message within 10 seconds. A trusted Android tether session can instead use the [reconnect protocol](TETHER.md). The receiver answers `ready`. One sender per process. The code rotates after 5 minutes idle or on disconnect. The client sends `ping` every five seconds. The server replies `pong`. The phone stops capture after 15 seconds without an acknowledgement while the page is running. Each binary message starts with a type byte.

| Byte | Payload |
|---|---|
| 1 | 640 × 480 or 1280 × 720 JPEG at up to 30 fps depending on sender, 512 KiB maximum per image |
| 2 | 960 signed little-endian 16-bit mono samples at 48 kHz |
| 3 | JSON array of monotonic milliseconds, acceleration including gravity x/y/z in m/s² and rotation alpha/beta/gamma in degrees/s. Missing axes are null. |
| 4 | Approved pointer action and two signed deltas |
| 5 | JSON array of latitude, longitude and accuracy in metres |
| 6 | Battery percentage and charging flag, one byte each |
| 7 | Approved gamepad button mask and two signed axes |
| 8 | PC to Android only, 960 stereo frames of interleaved signed little-endian 16-bit PCM at 48 kHz |
| 9 | Approved pen contact, absolute X, Y and pressure |
| 10 | [Negotiated sensor extensions](SENSORS.md), orientation metadata and individual revocation |
| 11 | [Approved Linux keyboard](PERIPHERALS.md#wire-format) text, editing keys and shortcuts |

The loopback dashboard uses a separate socket. It receives JPEGs and JSON events for pairing, peak level and motion. Any local process with access to loopback can potentially view or control this session. Use a trusted single-user PC. The receiver does not record media. Optional tether reconnection stores one pairing key. This prototype lacks production DoS protection and A/V drift correction. Background sharing is optional on Android. Linux device setup requires explicit confirmation.

## Development

Run `python -m unittest -v`. The optional browser smoke test uses generated media. Install Playwright, Chromium and WebKit with `python -m pip install playwright` and `python -m playwright install --with-deps chromium webkit`, then run `python smoke.py test.crt test.key` with a disposable loopback test certificate. See [the roadmap](ROADMAP.md) for physical acceptance criteria.

### Linux device checks

On a dedicated Linux test system, run `python linux_devices.py audio` with a working PulseAudio or PipeWire Pulse session and the PulseAudio utilities installed. It creates a temporary virtual microphone, sends a generated 500 Hz test signal and listens to that source only. Run `python linux_devices.py camera` with the optional camera requirements, FFmpeg and an idle v4l2loopback device. This sends a solid green frame to the virtual camera. Close call apps before starting. Neither test needs a phone. See [CI setup](.github/workflows/check.yml) for the isolated runner configuration.

## Monitoring and quality profiles

Incoming fps, video payload rate and motion samples are dashboard estimates. A slow dashboard can miss packets. In development builds, separate output counters show writes to the enabled devices. Check playback in the destination app as well.

The current Android source defaults to 1280 × 720 and requests 30 fps for both HD and 640 × 480. Browser profiles still offer Adaptive, Data saver (8 fps), Detail and Experimental HD. A lower-resolution input can be scaled or letterboxed. JPEGs above 512 KiB are skipped. On slower phones stop and try 480p. See [Linux call troubleshooting](LINUX_AV.md).

## Local motion feed

Optional and off by default. Generate a fresh token with `python -c "import secrets; print(secrets.token_hex(32))"`. Set the same private value in the environment variable `POCKETBRIDGE_MOTION_TOKEN` for the receiver and the client. Never put it in a URL, shared log or config tracked in Git. Start the receiver, pair the phone with motion selected, then run `python examples/motion.py` in the second terminal.

Local applications can open `ws://127.0.0.1:8765/api/v1/motion` with an `Authorization: Bearer <token>` header and no Origin header. Each text event is a JSON object with a `motion` array using the type 3 format above. Slow readers may skip samples. The socket closes when the phone disconnects. Restart the receiver without the variable to disable the endpoint. This feed omits media and pairing data. The existing dashboard still assumes a trusted single-user computer.

## Optional touchpad

The following instructions cover the CLI and browser dashboard. For the native GTK app with keyboard and dragging, see [Mouse and keyboard](PERIPHERALS.md#mouse-and-keyboard).

Off by default. Use only with a trusted phone on a single-user desktop. Pointer access lets the phone click anywhere in the current desktop session.

- On Windows, macOS or Linux X11 install `python -m pip install "pynput>=1.7.7,<2"` and append `--touchpad desktop` to the receiver command. macOS may ask for Accessibility access.
- On Linux including Wayland, use `python -m pip install "evdev>=1.7,<2"` and `--touchpad uinput` if the normal desktop user already has access to /dev/uinput. Keep the receiver unprivileged.
- In the phone browser or native Android client select **Touchpad**. You may deselect camera. Pair and press **Start sharing**. In the PC dashboard choose **Allow for this session**. Slide a finger across the pad and use the dedicated click and scroll buttons.
- Choose **Revoke control**, close the approving dashboard or stop the session to disable input. Reconnect for a fresh request. This CLI path accepts neither keyboard events nor held buttons. A failed driver setup disables pointer control without disabling other selected features. Restart without the flag to remove this capability.

The phone sends `touch:request` after pairing. Approval requires the current request ID on the loopback dashboard. On `touch:on`, phone packets contain four bytes (type 4, action, signed x, signed y). Actions are move (0, ±80 per axis), scroll (1, x=0, y=±1), left click (2) or right click (3). Click deltas must be zero. The receiver rate-limits events and sends `touch:off` when control ends.

## Optional location and battery

The Android app and compatible phone browsers can share either reading independently. Both options start off and reset on stop. Location needs explicit permission. Approximate mode rounds coordinates on the phone to two decimal places and reports at least 1000 m of uncertainty. This still reveals the surrounding area. Choose precise mode only when the PC needs it. Android uses the network provider for approximate readings and GPS when precise access is granted. A browser or operating system may use its own location services.

The dashboard displays the latest readings for up to 60 seconds and clears them on disconnect. PocketBridge does not save a location history or send coordinates to a map service. Anyone with dashboard access on this PC can see the readings while active. Neither reading enters the motion API.

Type 5 carries a JSON array of latitude, longitude and horizontal accuracy in meters. Type 6 carries a percentage byte followed by a charging flag (0 or 1). Battery updates run every 15 seconds on supported phones.

The motion graph shows the last five seconds of readings received by the dashboard. Switch between acceleration (X, Y, Z) and rotation (alpha, beta, gamma). The vertical scale adjusts to the signal, breaks represent unavailable axes or gaps over 250 ms, and stopping clears the in-memory trace.

## Browser file transfer

Use a trusted single-user PC and add `--files` to the receiver command. In the phone browser select **File transfer** and deselect camera if you only need files. Keep both pages visible. If your phone's file picker hides the browser, choose a file before pairing. Selecting a file alone does not send it.

1. Use one desktop dashboard tab. Pair and choose a nonempty file of up to 32 MiB on either side. Select **Offer selected file**.
2. The recipient sees the name and byte count. Choose **Receive file** to accept it into the browser, or **Decline**. Only accept files you trust. PocketBridge does not scan their contents.
3. Select **Save** to keep the received file before disconnecting. Closing the file channel or stopping clears unsaved data. Pair again after closing the channel.

The service forwards one acknowledged 64 KiB block at a time over a separate, session-bound connection. The relay does not save files. The recipient browser manages the temporary blob and saved copy. Hidden names, control characters and path separators are rejected. Pointer control and file sharing require separate sessions so a phone cannot use its pointer grant to accept a file. Remove `--files` to disable the feature. Browser clients only.

## View the PC screen or use the phone as a speaker

Start the receiver with `--display` and normal browser-trusted TLS, then select **Receive PC screen or audio** in the phone browser before pairing. The PC user chooses **Screen only**, **Screen and sound** or **Sound only**, then selects a source in the browser's own sharing prompt. For audio, try a Chromium tab with audio sharing checked. The phone starts muted. Tap **Enable sound** on the phone to listen.

- Use one desktop dashboard tab. Select only content you intend to share. The PC can decline by stopping the session. Stopping on either side, closing the presenting dashboard, or ending the source track ends sharing.
- Sound-only mode still uses the browser's display picker. It stops and removes the video track before negotiating a connection. Available audio sources depend on the browser and operating system.
- This mirrors an existing window, screen or tab. It does not create an extra OS monitor or replace your default audio output. Display sessions are separate from file transfer, input and phone capture.
- Media uses direct WebRTC without configured external STUN or TURN services. Local UDP and peer discovery must work between the devices. The selected route can use a different network interface from the pairing socket. No internet relay fallback is configured. Use a trusted local network and keep the phone page visible.
- Remove `--display` to disable the extension. The feature is browser-only.

## Browser gamepad

Enable one receiver backend, then select **Use as gamepad** on the phone. Confirm on the computer. Hold the left stick and tap A, B, X, Y, LB, RB, LT or RT. The triggers are digital. Landscape mode gives more room. Apps must accept controller input. Keep the dashboard tab open.

- **Linux** uses `--gamepad uinput`, the optional Python package `evdev` and user access to `/dev/uinput`. Use a narrowly scoped local permission. Never run the receiver as root or grant everyone access. Mappings follow the [Linux gamepad specification](https://docs.kernel.org/input/gamepad.html).
- **Windows** uses `--gamepad xbox` for an existing trusted `vgamepad` and ViGEmBus setup. Keep this experimental backend disabled if those prerequisites are missing. The [upstream setup](https://github.com/yannbouteiller/vgamepad#installation) may launch a driver installer. PocketBridge does not install it.
- There is no macOS gamepad driver adapter yet. Browser gamepad mode works independently of the native capture apps.

The receiver accepts gamepad reports only in a dedicated session after one dashboard approves. Type 7 carries a bit mask (A, B, X, Y, LB, RB, LT, RT from low to high), then signed X and Y from −127 to 127, positive right and down. Full reports repeat every 50 ms. A 500 ms gap after input releases the controls and ends the session. Revoke, close the approving tab or stop on either side to disconnect. Restart without `--gamepad` to disable it.

## Performance checks

See [performance measurements](PERFORMANCE.md) for the generated stream test, optional FFmpeg codec comparison, boundaries of the measurements and phone profiling procedure. A dashboard warning identifies unavailable adapters and shows the number of stale frames or sound blocks skipped at slow virtual devices.
