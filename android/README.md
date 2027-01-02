# PocketBridge Android source

Experimental sender for Android 8 and newer. Kotlin, CameraX, AudioRecord, SensorManager and a pinned OkHttp WebSocket. See [alpha APK and setup](../docs/README.md).

For the current [matched Android and Linux preview](../PROGRESS.md), start with the [native desktop guide](../DESKTOP.md). It covers the single-scan QR, explicit approval, radio access, desk view, Sway display, selected transfers, narrow remote modes and optional private Wi-Fi. Use the matching test APK and DEB together. Use v0.5.2-alpha.

The 0.5.2-alpha test pair adds [tool switching](../DESKTOP.md#switch-tools-without-scanning-again). Stop sharing on the phone to release devices while keeping the connection. Disconnect ends it. The connected picker can stay idle for 30 minutes. [Background sharing](../DESKTOP.md#keep-sharing-in-the-background) uses an opt-in foreground notification.

## Development checks

Use JDK 17, Gradle 8.11.1 and Android SDK 36. From this directory run `gradle :app:testDebugUnitTest` for JVM tests. The Android source job runs only JVM tests. The separate [direct USB test](../USB.md) builds a debug app with the `.dev` suffix and runs instrumentation against the installed receiver. Its artifacts are for testing only.

## Automatic USB tethering

Use the [Linux call guide](../LINUX_AV.md) with the current debug APK and DEB. The [earlier tether guide](../TETHER.md) covers v0.1.1-alpha. The dedicated `#pbt1=` QR carries the private endpoint and public certificate pin. Opt into one remembered PC for authenticated discovery while the app is visible. USB debugging is unnecessary. Sharing still requires a tap.

## Direct USB

Follow the [USB guide](../USB.md) and use the matching test receiver. A dedicated QR format accepts only `https://127.0.0.1:8443/#usb1=<lowercase SHA-256 of leaf certificate DER>` with the same certificate and code checks.

## Network connection

1. Run the desktop receiver with `python bridge.py --bind 192.168.42.10 --ephemeral --open-dashboard`, replacing the address with the computer's private IPv4 address. Alternatively supply a certificate with a matching IP subject alternative name. A private CA does not have to be installed on Android for this client.
2. Scan the QR directly from the local dashboard on a computer you trust. Never scan a forwarded image. The scanner uses the camera locally. It does not enable camera streaming.
3. Check the computer address, select devices and tap Start sharing. Compare the six digits and approve on Linux. Only manual mode and older receivers require a typed code. Android permissions are requested for selected capture features. The computer receives no media until pairing succeeds.
4. Start while visible. With background mode enabled, use the notification or **Disconnect** to stop sharing. A new manual pairing needs a fresh code.

The QR encodes `https://<private IPv4>:8443/#pb1=<lowercase SHA-256 of leaf certificate DER>`. Network mode accepts only RFC 1918 addresses. The client verifies the scanned leaf fingerprint, date and hostname. Redirects and system proxies are disabled for this connection. The scan is trusted only in memory. Rescan after certificate rotation or process restart. No long-term pairing credential is stored.

The native sender requests 30 fps at 1280 × 720 by default or 640 × 480 with HD off, using JPEG video, mono 48 kHz PCM and motion up to 50 Hz. The browser remains available. Physical tests and production signing remain pending.

## Readings and pairing

Use [individual sensor controls](../SENSORS.md) and optional [local biometric confirmation](../AUTHENTICATION.md) with a matching development receiver. A successful local prompt can authorize one save only.

## Linux desktop controls

The [peripheral guide](../PERIPHERALS.md) covers the native touchpad, gamepad, tablet and muted phone speaker. The development Linux window must approve each request.

## Touchpad with the CLI

Start the PC with one of the [optional mouse backends](../README.md#optional-touchpad). Select Touchpad on Android and allow it on the desktop after pairing. A touchpad-only session needs no camera or audio capture after the initial QR scan. Revoke from the approving dashboard or stop on Android to end access.

## Phone radios

The [Linux radio guide](../RADIOS.md) describes the optional Bluetooth and hotspot mode. Compiling against API 36 enables the public tethering callback. The minimum OS remains Android 8. The app uses the Android 12 Nearby devices permission model for BLE and avoids location-based scanning on older versions.
