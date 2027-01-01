# PocketBridge development plan · Android and Linux first

## Primary outcome

Connect a phone, keep the existing internet route and use a chosen peripheral in a real desktop application. A returning phone should reconnect idle. A new phone should pair with one QR scan and visible consent on the PC. If a call fails, the desktop should say which step to fix. [Evidence](PROGRESS.md) records completed tests. [Hardware checks](HARDWARE.md) stay pending until Hassan runs them. This plan extends the [platform roadmap](ROADMAP.md).

## Rules shared by every phase

- Keep the Linux window unprivileged. Ask for approval before driver setup. Never change network settings, install a driver on the owner's PC, change system login, publish builds or replace public links as part of development.
- Bind the receiver to one chosen private interface. Preserve USB tethering with mobile data. No ADB or USB debugging is needed for network use. Never silently move a session to a different interface.
- Keep certificate pinning, independent user decisions for sensitive features and a clear stop control at both ends. No unattended capture or keyboard grants. End active devices on disconnect and supported lock or sleep signals. A remembered connection goes to standby.
- Never log invitations, pairing codes, keys, text, coordinates or media. Use generated fixtures and disposable input targets. Report tests with the exact source revision and separate emulator, desktop and physical measurements.
- Keep older manual mode available. Ship extensions only when both peers advertise support. If the intended receiver is missing a feature, explain the requirement on the phone. A user should never be left guessing why Start sharing did nothing.

## 1 · Pair with one scan

**Build first.** The Linux app generates a short-lived, single-use invitation beside a pinned private endpoint. Use a structured QR payload and keep the invitation out of the URL. Android validates the payload and pin, hides the code field, lets the owner review device choices and requests a connection on Start sharing. The PC and phone show the same short comparison number. Approve or decline locally. Never ask the user to type this number. Saving a PC remains optional with its own local confirmation. Input privileges need a separate grant.

The desktop permits one pending request. Bind the approval to that request and discard stale window actions. Invalidate competing scans, denials, expiry and disconnects. Never reuse a canceled invitation or accept queued media while waiting. Keep a manual pairing mode for older apps. Do not publish the native invitation through the browser dashboard.

**Exit tests** — Invalid payloads and addresses, wrong pin, timeout, stale action, two phones racing, rejection and replay, no media before approval, immediate stop, manual fallback, stored trust and reconnect. Decode the actual QR in a disposable desktop test and drive Android's scanner callback in an emulator. Physical camera scanning, several screen sizes and low light remain manual.

## 2 · Automatic call diagnostics

**Build second.** Observe call health from phone session, camera and microphone creation, delivery rate, audio activity, frame drops and stale data. Distinguish a missing driver from a missing permission, idle phone, busy device, stalled capture and quiet microphone. Do not flag an intentional single-device session as a failure. Do not open a camera or microphone just because a user paired.

Offer an explicit **Test my call** action for an independent consumer test. Select PocketBridge devices by name, never fall back to unrelated devices, bound the sample, show results and release both tracks. Explain when browser permissions, missing browsers or unsupported APIs prevent a conclusion. Keep checks local. Avoid claiming that a preview or device write proves website capture. Do not store recordings.

**Exit tests** — Deterministic healthy, missing, slow, silent, frozen, failure and recovery traces. Check UI decisions and cancellation under Xvfb. Measure 720p with generated moving frames and alternating tones over a simulated tether with concurrent requests. Run Chrome on PulseAudio and PipeWire-Pulse plus a Firefox compatibility probe. Physical acceptance requires actual call permissions, a 30-minute conversation, speech, lip sync, temperature and concurrent mobile browsing.

## 3 · Wireless, hotspot and Bluetooth

1. Add an explicit Linux connection choice for USB tether, phone Wi-Fi hotspot, trusted local Wi-Fi and Bluetooth tethering. Show the adapter and selected private IP. Reject duplicate or ambiguous choices. Keep driver setup separate from transport selection.
2. Hotspot and Wi-Fi use the same pinned invitation. The app connects directly to the selected interface. Detect isolation or firewall failure and explain it. Do not request hotspot credentials, enable radios, start a public listener or relay through the internet.
3. Bluetooth PAN uses OS-level pairing and Android Bluetooth tethering. Identify a private adapter with an on-link route and confirm the choice. Start conservatively with controls, telemetry and optional audio. Warn on high video load. A PAN test is not proof of a direct Bluetooth HID peripheral.
4. Evaluate direct Bluetooth keyboard, mouse and presentation control separately through platform-supported HID APIs. Verify profile availability, pairing permissions, bond removal and release of held keys. Keep unsupported handsets on the network mode. Do not promise camera transport over HID.

**Exit tests** — Linux network namespaces representing phone gateway and local peers, parallel VPN and wired routes, inaccessible peers, IP replacement, unplug, no leaked listeners or route changes. Physical Wi-Fi isolation, hotspot power use, PAN throughput, HID negotiation and reconnect require phones and radios.

## 4 · Document camera

Add a rear-camera workspace with focus lock, torch when available, rotation, crop and freeze. Keep the output dimensions, frame clock and PC device stable while switching. Indicate frozen content on both screens. Release the frozen frame immediately on stop. Do not save a document without a separate export action.

**Exit tests** — Printed-marker fixtures for boundaries, rotation, cropping, freeze and resume. Keep audio continuous and the browser stream alive. Test actual autofocus, glare, page legibility and thermals on hardware.

## 5 · Extended display

Keep screen mirroring available as its own mode. A true extension must create a second display that appears in desktop settings. Separate backend-specific monitor provisioning from capture, encoder, transport, Android decoder and optional input. Probe compositor support. Start with an isolated Linux virtual display and an independent test window. Restore the previous display layout on stop or connection failure. Never reconfigure a personal desktop automatically.

**Exit tests** — Prove a window can occupy the extra display without appearing on the first. Measure resize, rotation, reconnect, bounded frame queues and teardown. Gate privileged drivers, real Wayland compositor integration and Windows signed display drivers on platform support and approval.

## 6 · Selected files and clipboard

Extend the existing browser transfer protocol to native peers. Use Android's document picker and a Linux destination dialog. Show the name, size, direction and recipient. Require acceptance before bytes move. Bound memory, isolate paths, reject overwrites and clean partial data. Resume only an explicitly selected transfer with the original peer. Send a selected text snippet through a separate preview and confirmation. Never monitor clipboard history.

**Exit tests** — Empty and large files, traversal names, duplicate names, disk full, disconnect, mismatched resume, rejection and checksum verification. Benchmark call continuity under load. No automatic opening or logging of content.

## 7 · Presentation and media remote

Add a one-handed presentation surface for next, previous, blank and exit. Keep media keys separate from unrestricted typing. Confirm permissions on the PC. Support repeat limits, a large stop action and a narrow command allowlist. Never accept remote shell commands.

**Exit tests** — Read back approved keys on isolated Linux targets. Reject arbitrary commands, stale grants and wrong modes. Test focus changes and disconnect mid-gesture. Validate popular slide viewers and media apps on real desktops.

## 8 · Desk mode

Offer an optional docked view with clock, battery, charging, active transport, camera and microphone health, quick stop and privacy indicators. Keep notification access off. Respect screen lock and foreground restrictions. Do not persist sensor history or pretend the phone can keep capturing after the OS suspends it.

**Exit tests** — Synthetic low battery, missing telemetry, stale data, rotation, sleep and wake, reconnect without capture. Measure energy and temperature in a real 30-minute session before enabling always-on behavior.

## Release and review

For each phase, record the test package revision, checksums, tests, known gaps and rollback. Gate Windows and other platforms individually. Only a signed release candidate with hardware results, an upgrade and removal rehearsal, privacy review and Hassan's approval may replace public downloads. [Compatibility and recovery](SUPPORT.md) remains the operator reference.
