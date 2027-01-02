# PocketBridge development plan · Android and Linux first

## Primary outcome

Connect a phone, keep the existing internet route and use a chosen peripheral in a real desktop application. A returning phone should reconnect idle. A new phone should pair with one QR scan and visible consent on the PC. If a call fails, the desktop should say which step to fix. [Evidence](PROGRESS.md) records completed tests. [Hardware checks](HARDWARE.md) stay pending until Hassan runs them. This plan extends the [platform roadmap](ROADMAP.md).

## Current checkpoint

All nine Android and Linux phases have a development implementation. [Evidence and matched packages](PROGRESS.md) distinguish automated results from checks that need Hassan's hardware. The public v0.5.0-alpha prerelease is for supervised testing. Earlier releases predate these features. Use USB tethering by default.

| Phase | Available in the native test pair | Remaining gate |
|---|---|---|
| 1 | Scan once, compare and approve, optional idle USB reconnect | Optical scanning, screen sizes and physical replug |
| 2 | Automatic output checks and optional browser probe | Sustained 720p30 on a real call with carrier internet |
| 3 | Approved BLE discovery and battery reads, phone Bluetooth output, hotspot reporting | Real accessories and hotspot coexistence. Android owns the controller and settings |
| 4 | Rear camera, rotate, crop, torch, center focus and freeze | Camera hardware, focus behavior and page legibility |
| 5 | [Independent Sway monitor](DISPLAY.md), three sizes, view-only Android client | Real Sway setups. Other compositors and signed platform drivers need separate backends |
| 6 | Selected files and text both ways, confirmation and verification | Android document providers and Linux filesystem support. Transfers run separately from calls |
| 7 | Four slide commands and four media controls with separate grants | Slide viewer shortcuts, keyboard layouts and media key routing |
| 8 | Optional foreground clock, power and live Linux output readings | Physical battery, rotation and thermal behavior |
| 9 | Single-session private LAN selection in GTK | Real Wi-Fi isolation, roaming, firewalls and sleep |

Additional accessory services, BLE subscriptions, headset microphone forwarding, automatic hotspot changes, transparent BlueZ or Wi-Fi adapter emulation, unattended clipboard sync and background capture are outside this preview. Each new accessory profile needs a specific permission model and physical compatibility evidence.

## Rules shared by every phase

- Keep the Linux window unprivileged. Ask for approval before driver setup. Never change network settings, install a driver on the owner's PC, change system login, publish builds or replace public links as part of development.
- Bind the receiver to one chosen private interface. Preserve USB tethering with mobile data. No ADB or USB debugging is needed for network use. Never silently move a session to a different interface.
- Keep certificate pinning, independent user decisions for sensitive features and a clear stop control at both ends. No unattended capture or keyboard grants. End active devices on disconnect and supported lock or sleep signals. A remembered connection goes to standby.
- Never log invitations, pairing codes, keys, text, coordinates or media. Use generated fixtures and disposable input targets. Report tests with the exact source revision and separate emulator, desktop and physical measurements.
- Keep older manual mode available. Ship extensions only when both peers advertise support. If the intended receiver is missing a feature, explain the requirement on the phone. A user should never be left guessing why Start sharing did nothing.

## 1 · Pair with one scan

**Implemented in the native test pair.** The Linux app generates a short-lived, single-use invitation beside a pinned private endpoint. Use a structured QR payload and keep the invitation out of the URL. Android validates the payload and pin, hides the code field, lets the owner review device choices and requests a connection on Start sharing. The PC and phone show the same short comparison number. Approve or decline locally. Never ask the user to type this number. Saving a PC remains optional with its own local confirmation. Input privileges need a separate grant.

The desktop permits one pending request. Bind the approval to that request and discard stale window actions. Invalidate competing scans, denials, expiry and disconnects. Never reuse a canceled invitation or accept queued media while waiting. Keep a manual pairing mode for older apps. Do not publish the native invitation through the browser dashboard.

**Exit tests** — Invalid payloads and addresses, wrong pin, timeout, stale action, two phones racing, rejection and replay, no media before approval, immediate stop, manual fallback, stored trust and reconnect. Decode the actual QR in a disposable desktop test and drive Android's scanner callback in an emulator. Physical camera scanning, several screen sizes and low light remain manual.

## 2 · Automatic call diagnostics

**Implemented in the native test pair.** Observe call health from phone session, camera and microphone creation, delivery rate, audio activity, frame drops and stale data. Distinguish a missing driver from a missing permission, idle phone, busy device, stalled capture and quiet microphone. Do not flag an intentional single-device session as a failure. Do not open a camera or microphone just because a user paired.

Offer an explicit **Test my call** action for an independent consumer test. Select PocketBridge devices by name, never fall back to unrelated devices, bound the sample, show results and release both tracks. Explain when browser permissions, missing browsers or unsupported APIs prevent a conclusion. Keep checks local. Avoid claiming that a preview or device write proves website capture. Do not store recordings.

**Exit tests** — Deterministic healthy, missing, slow, silent, frozen, failure and recovery traces. Check UI decisions and cancellation under Xvfb. Measure 720p with generated moving frames and alternating tones over a simulated tether with concurrent requests. Run Chrome on PulseAudio and PipeWire-Pulse plus a Firefox compatibility probe. Physical acceptance requires actual call permissions, a 30-minute conversation, speech, lip sync, temperature and concurrent mobile browsing.

## 3 · Use the phone's radios from Linux

See the [radio implementation and limitations](RADIOS.md). Keep USB tethering as the data connection. The phone supplies Bluetooth and hotspot functions even when the PC has no radio. Android owns the hardware. Do not substitute a Bluetooth network connection for access to accessories.

1. Show a Phone radios panel. Report availability, permission state and supported actions separately. Require a foreground choice on Android and a visible session on Linux. Use the pinned connection. Stop requests, discovery and subscriptions on lock, disconnect, permission loss or revoke. Do not store identifiers or scan history.
2. Start with [Bluetooth Low Energy](https://developer.android.com/develop/connectivity/bluetooth/ble/ble-overview). Let the PC request a time-limited scan after phone approval. Use opaque session handles for results. Select a device on Linux and confirm on Android before connecting. Discover supported GATT services, read a battery level where available and bridge specific sensor notifications to Linux consumers. Enforce timeouts, rate limits and per-service permissions. Never forward arbitrary writes. Keep OS bonding on the phone.
3. For headphones already connected to Android, test routing the Linux speaker stream to the phone's chosen output. Check codec latency and mic availability independently. Evaluate specific Classic profiles one at a time. [Android's Bluetooth stack](https://source.android.com/docs/core/connect/bluetooth) owns the controller. A stock app has no public raw HCI passthrough. Keep a native BlueZ controller, unrestricted discovery by unrelated apps and universal headset support explicitly unsupported until proven with a separate platform backend.
4. Show the active USB session separately from Wi-Fi hotspot state. Read hotspot state through [Android's tethering callback](https://developer.android.com/reference/android/net/TetheringManager.TetheringEventCallback) on API 36+. Show unknown on older or restricted phones. Let the phone owner stop sharing and open wireless settings locally. Where platform APIs allow it, evaluate user-confirmed hotspot start and stop, never taking ownership of an existing hotspot. Respect [Soft AP restrictions](https://source.android.com/docs/core/connect/wifi-softap). Do not expose passwords, client identifiers or private settings. A local-only hotspot has no internet. Do not represent it as mobile data sharing or expose it as a Linux Wi-Fi adapter.
5. Separately offer trusted Wi-Fi as an optional connection. Choose one private interface explicitly. Preserve pinning, report isolation and stop on interface change. Never switch routes silently.

**Exit tests** — Simulate permission denial, radio off, timeout, stale handle, revoked access, missing services and interrupted links. Test synthetic battery notifications, concurrent hotspot and USB states, unsupported APIs and unchanged network routes. Require a real Android device for radio range, headphones, pairing dialogs, accessory compatibility, carrier restrictions and simultaneous hotspot plus USB internet.

## 4 · Document camera

Use a rear-camera workspace with a center focus request, torch when available, rotation, crop and freeze. Keep the output dimensions, frame clock and PC device stable while switching. Indicate frozen content on both screens. Release the frozen frame immediately on stop. Do not save a document without a separate export action.

**Exit tests** — Printed-marker fixtures for boundaries, rotation, cropping, freeze and resume. Keep audio continuous and the browser stream alive. Test actual autofocus, glare, page legibility and thermals on hardware.

## 5 · Extended display

Keep screen mirroring available as its own mode. A true extension must create a second display that appears in desktop settings. Separate backend-specific monitor provisioning from capture, encoder, transport, Android decoder and optional input. Probe compositor support. Start with an isolated Linux virtual display and an independent test window. Restore the previous display layout on stop or connection failure. Never reconfigure a personal desktop automatically.

**Exit tests** — Prove a window can occupy the extra display without appearing on the first. Measure resize, rotation, reconnect, bounded frame queues and teardown. Gate privileged drivers, real Wayland compositor integration and Windows signed display drivers on platform support and approval.

## 6 · Selected files and clipboard

Extend the existing browser transfer protocol to native peers. Use Android's document picker and a Linux destination dialog. Show the name, size, direction and recipient. Require acceptance before bytes move. Bound memory, isolate paths, reject overwrites and clean partial data. Resume only an explicitly selected transfer with the original peer. Send a selected text snippet through a separate preview and confirmation. Never monitor clipboard history.

**Exit tests** — Empty and large files, traversal names, duplicate names, disk full, disconnect, mismatched resume, rejection and checksum verification. Keep transfers exclusive so file traffic cannot share the media session. Revisit concurrent calls only after a separate bandwidth and privacy review. No automatic opening or logging of content.

## 7 · Presentation and media remote

Add a one-handed presentation surface for next, previous, blank and exit. Keep media keys separate from unrestricted typing. Confirm permissions on the PC. Support repeat limits, a large stop action and a narrow command allowlist. Never accept remote shell commands.

**Exit tests** — Read back approved keys on isolated Linux targets. Reject arbitrary commands, stale grants and wrong modes. Test focus changes and disconnect mid-gesture. Validate popular slide viewers and media apps on real desktops.

## 8 · Desk mode

Offer an optional docked view with clock, battery, charging, active transport, camera and microphone health, quick stop and privacy indicators. Keep notification access off. Respect screen lock and foreground restrictions. Do not persist sensor history or pretend the phone can keep capturing after the OS suspends it.

**Exit tests** — Synthetic low battery, missing telemetry, stale data, rotation, sleep and wake, reconnect without capture. Measure energy and temperature in a real 30-minute session before enabling always-on behavior.

## 9 · Trusted Wi-Fi

From the native desktop, choose an active private IPv4 adapter explicitly. Use the same pinned Android QR and fresh confirmation as the USB flow. Disable saving, discovery and manual pairing in this mode. Bind to the chosen address and interface, restrict source addresses to that subnet and expire an unused listener. End the session on disconnect or detected network change. Do not modify any default route, wireless settings or firewall.

**Exit tests** — Reject overlapping networks, unsupported addresses, wrong adapters and expired selection. Use separate network namespaces to check TLS pinning, consent, ping, teardown, address loss and the independent USB route. Check selection, cancellation and return to USB in the installed GTK app. Validate real access points separately. Never infer trust from a network name.

## Release and review

For each phase, record the test package revision, checksums, tests, known gaps and rollback. Gate Windows and other platforms individually. Keep preview assets versioned and preserve prior releases. A stable release still needs durable signing, hardware results, upgrade and removal checks, privacy review and Hassan’s approval. [Compatibility and recovery](SUPPORT.md) remains the operator reference.
