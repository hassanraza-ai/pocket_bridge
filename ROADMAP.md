# PocketBridge development plan · v0.2 to v1.0

The [Android and Linux plan](PLAN.md) tracks one-scan pairing, call checks, phone-owned Bluetooth and hotspot functions, document and display modes, selected transfers, remotes, desk view and trusted Wi-Fi. This roadmap tracks the wider platform and release work.

**First outcome** — On Linux, plug in an Android phone, keep mobile internet over USB tethering, and select PocketBridge as the camera and microphone on a normal video-call website. Both inputs must work together, and disconnecting must stop them. A dashboard preview alone cannot establish that this works.

This is a development sequence. A version advances after its exit tests pass. [Progress and evidence](PROGRESS.md) records what actually ran. [The original plan](https://github.com/hassanraza-ai/pocket_bridge/blob/717809d3cd94862ed98e31a80479089e058c4ac13d3bba17c8ef0e8c3cdbfe86/ROADMAP.md) covers the earlier prototypes. Public packages stay on their last approved versions until Hassan approves publication.

## Reference configuration and responsibilities

- First target Android 8+ and Linux x86-64, starting with Debian or Ubuntu, both X11 and Wayland. Exercise PulseAudio and PipeWire with Pulse compatibility. Extend Linux packaging to Fedora after the initial acceptance run. Develop the Windows backend against the same media interface. Keep existing macOS and iOS source paths working where possible, with separate hardware gates.
- Keep capture on Android, network and session ownership in the receiver, and OS-specific device creation behind adapters. Keep the web dashboard as a diagnostic and control surface. A call app must keep receiving media without displaying the preview.
- The phone supplies the IP gateway. PocketBridge never takes over DHCP, routing, DNS or mobile data. Manual private-IP pairing stays available if discovery is blocked. USB debugging is unnecessary for tether mode.
- Capture requires an explicit feature selection. Remembering a computer permits an authenticated idle connection only. Require per-session desktop permission for input control. Keep pairing data, private keys, media and coordinates out of logs. Exit on permission loss, disconnect, lock or stop. Verify cleanup before reuse.
- Automated runs cover deterministic workloads, emulator behavior, real virtual devices and clean installs. Hassan handles physical tests. Archive the commit, package hashes, test environment and anonymized results for each candidate. Flag missing evidence explicitly.

## Definition of a smooth Linux call

| Dimension | Initial target and method |
|---|---|
| Video throughput | Request 1280 × 720 at 30 fps. Also support 640 × 480 at 30 fps. In an independent browser count changed frame IDs over 20 seconds after warm-up. Pass at ≥29 distinct fps, p95 frame gap ≤50 ms, no gap ≥250 ms. Record the actual values. |
| Microphone | 48 kHz mono, signed 16-bit PCM in 20 ms blocks. Alternate 500 and 1000 Hz once per second. Detect a tone in ≥95% of browser probes and ≥18 changes in 20 seconds. Limit steady-state device skips to 5 audio blocks and 6 video frames. Track startup separately and confirm live speech in a call. |
| Concurrent traffic | Keep a single PC default route through the simulated phone and complete ≥60 requests to a separate upstream host during the media test. Verify route equality before and after. On hardware use mobile data and confirm the selected route, browsing and call traffic simultaneously. |
| Delay and sync | Measure end-to-end delay by filming source and output together. Aim for a median below 100 ms and p95 below 150 ms. Measure a clap at the beginning and end of a 30-minute call. Aim for audio/video skew within 80 ms. Do not infer either result from socket arrival times. |
| Recovery | Stop and replug ten times, including an IP change and an interrupted stream. Confirm device cleanup, fresh authentication and no unattended capture. Track cold-start and reconnect times. |
| Compatibility | First verify Chrome, Firefox, OBS and a real conferencing site on Linux. Record the browser build, desktop session, kernel, driver and phone. Document apps that filter virtual devices. Respect browser and application permission prompts. |

## v0.2 · Capture, transport and frame pacing

**Dependencies** — Current pinned TLS pairing, USB network monitoring, CameraX, AudioRecord and independently bounded receiver queues.

1. Replace the 15 fps limit with timestamp-based pacing, request 30 fps from the camera and keep only the latest available frame. Default to 720p and allow 480p for slower phones. Reuse buffers and skip unnecessary image transforms. Test jitter, stalls and clocks that restart.
2. Bound queuing under congestion, lower image quality before accumulating stale video, and protect the 20 ms microphone stream. Track capture, encode, receive, virtual output and browser rates separately. Measure p50/p95 frame gaps, bitrate, CPU, memory, heat and battery.
3. Benchmark the compatible JPEG path against a hardware H.264 prototype using Android MediaCodec and a desktop decoder. Negotiate codecs explicitly with a versioned capability exchange, timestamp media on a common monotonic clock and reject malformed sizes. Test decoder resets, keyframes, resolution changes, A/V skew and older peers. Keep JPEG fallback until performance, packaging and licensing are validated.
4. Consider optional 1080p and 60 fps only on devices that sustain them without harming audio or tethered traffic.

**Exit** — Meet the media targets above with a reproducible synthetic workload and a physical Android call. If the handset misses the target, identify the slowest stage before raising resolution or bitrate. Keep emulator throughput separate from physical FPS.

## v0.3 · Linux devices and system integration

**Dependencies** — Begin alongside v0.2 using deterministic test streams. Require v0.2 hardware results for release.

- Use [v4l2loopback](https://github.com/v4l2loopback/v4l2loopback) with a dedicated PocketBridge label and browser-compatible exclusive capture. Never claim an unrelated virtual camera. Detect ambiguous names, missing write access and busy devices. Expose a camera only for opted-in video. Start a private audio source through PulseAudio or [PipeWire-Pulse](https://docs.pipewire.org/page_man_pipewire-pulse_1.html) and clean it up on disconnect.
- Provide one launch path for both devices, plus preview-only and single-device modes. Show missing prerequisites independently. Never run the receiver as root. Separate driver provisioning from ordinary operation. Include kernel-header, Secure Boot, module conflict and rollback instructions.
- Validate simultaneous browser camera and microphone reads with real OS devices and synthetic media, then repeat on physical hardware. Check that stopping one output cannot interrupt another and that missing drivers leave diagnostics usable.

**Exit** — System selectors show the intended inputs in two independent consumers. A website can request them through standard browser permission controls. The Linux setup guide works from a clean user account. Normal disconnect leaves no live capture or temporary microphone.

## v0.4 · Desktop control center and installer

**Development status** — The [native GTK preview](DESKTOP.md) and DEB support camera and microphone setup, pairing, diagnostics, preview, optional startup, stopping and forgetting. [Automated results](PROGRESS.md) cover a disposable Linux VM. Wayland, signed kernel enrollment, a real reboot, assistive technology review, upgrades on a user system and physical calls still need validation.

**Dependencies** — Stable Linux adapter state and diagnostics from v0.3.

- Build a small native desktop shell over a local, access-controlled receiver interface. Include connection state, current devices, camera profile, audio meter, preview, drops and clear stop/forget controls. Keep command-line and headless paths.
- Add a guided first run that detects OS and drivers, explains proposed changes before elevating a narrowly scoped installation step, then verifies both devices. Add keyboard navigation, high contrast, screen reader status and notifications for capture. Make login startup opt-in.
- Package a versioned DEB and portable Linux option. Preserve user settings on upgrade and remove only owned configuration on uninstall. Test cancellation, dependency failure, reboot and rollback.

**Exit** — A first-time user can install, pair, join a call, stop and remove PocketBridge without routine terminal commands. UI state follows the actual driver and session state.

## v0.5 · Reliable reconnect and trusted devices

**Development status** — Android Keystore protection and opt-in Linux Secret Service migration are implemented. Simulated challenge rotation and emulator reconnection are covered. The GTK receiver pauses on supported lock and suspend signals until an explicit restart. Physical replug, suspend and permission-loss tests remain open.

**Dependencies** — User-facing consent and status surfaces. Preserve the existing one-phone tether pairing while migrating.

- Test duplicate cables, delayed DHCP, gateway changes, VPNs, lock, sleep, permission revocation and transport loss. Back off retries and pause after deliberate disconnect. Never fall back to another network silently.
- Move persistent credentials to Android Keystore and an appropriate per-user desktop secret store. Design migration, expiry, replacement and revocation. Keep no-save pairing available. Show the transport, device identity and last successful connection without leaking addresses into telemetry.
- Reconnect to standby only. Stop capture and revoke pointer grants on interruption. Explain when Android requires a foreground app or a USB setting change.

**Exit** — Ten successful replug cycles with fresh session challenges. A forgotten peer, stale proof or replaced certificate cannot restart a session. Capture always needs a fresh user action.

## v0.6 · Speaker and input peripherals

**Development status** — The [Android and GTK preview](PERIPHERALS.md) includes per-session input approval and a separate Linux playback device. Linux virtual device readback and Android audio playback have automated coverage. Physical control feel, monitor mapping, app recognition and playback latency remain open.

**Dependencies** — Separate permissions and channel budgets from v0.5.

- Add an opt-in desktop audio sink for phone playback with a bounded jitter buffer, mute, volume and feedback protection. Keep it isolated from microphone capture. Make screen mirroring a separate permission.
- Extend the touchpad to gestures and configurable sensitivity. Use existing Linux desktop or uinput backends. Add a gamepad with axis calibration and a drawing tablet with absolute coordinates, pressure only where available and screen mapping.
- Require visible desktop approval, an emergency revoke action and release of all held keys/buttons on any failure. Discard stale input on reconnect.

**Exit** — Independent speaker, pointer, gamepad and drawing tests pass under supported desktops. Disconnect mid-drag leaves no stuck input. Simultaneous playback cannot loop back into the microphone by default.

## v0.7 · Motion, GPS and environmental sensors

**Development status** — The [sensor preview](SENSORS.md) includes motion, battery, location, light and proximity, a redacted GTK summary, per-sensor stop actions and authenticated local motion and position clients. The offline clients have synthetic calibration and expiry tests. Physical sensor fidelity and permission behavior on target handsets are open.

**Dependencies** — Negotiated capabilities and independent subscription lifetimes.

- Report available sensors, sampling rates, units, coordinate frames, accuracy and timestamps. Add calibration, orientation compensation, rate limits and stale-data indicators.
- Offer motion through gamepad mapping or a documented, authenticated local API. Expose GPS to consenting mapping clients, with coarse location by default. Integrate brightness or proximity only when hardware reports it and an application has a supported consumer.
- Document the distinction between OS device support and app-specific data. Never impersonate a website's location permission or retain sensor history by default.

**Exit** — Reproducible traces match test fixtures for stationary, rotated and absent sensors. Revocation closes only the relevant stream. Verify at least one real consumer for each claimed integration.

## v0.8 · Phone-assisted authentication

**Development status** — [Optional Android confirmation](AUTHENTICATION.md) applies to the current pairing save. Passkeys remain with the browser and website. An enrolled biometric on a real phone is pending. Computer login integration is gated by approval, security review and independent recovery.

**Dependencies** — Protected credential storage, revocation and separate security review.

- Prefer platform [cross-device passkeys](https://fidoalliance.org/passkeys/) for supported websites. Use Android's local biometric prompt for sensitive PocketBridge actions. Keep fingerprint data on the phone within the [Android biometric security boundary](https://source.android.com/docs/security/features/biometric).
- Evaluate desktop approval using platform-supported authenticators, explicit relying-party identity and short-lived, session-bound challenges. Keep OS login integration experimental with a separate test account and an independent recovery method. Do not change default login settings.

**Exit** — Verify consent, cancellation, expiry, phishing resistance, lost-phone recovery and revocation in an isolated environment before any login integration ships. No raw fingerprints or biometric templates cross the link.

## v1.0 · Linux and Windows release readiness

**Development status** — [Support matrix and rollback](SUPPORT.md) describe the Linux preview and Windows device discovery. Disposable VM testing covers Linux package version transitions and a Windows Server install and reinstall. Physical acceptance, Windows 11 driver checks, signed upgrades, signing custody and release approval remain open.

**Dependencies** — Close the core quality and privacy gates. Keep optional features experimental until individually verified.

- Keep protocol and receiver CI on Windows throughout. After Linux acceptance, implement Windows device discovery, a compatible virtual camera, microphone source and native input paths. Decide on third-party backends versus signed drivers using installation, permission, licensing, latency and removal tests.
- Run clean-machine installation and upgrade tests for Linux and Windows 11, including browser calls, OBS, device contention, sleep, network changes and 30-minute thermal runs. Preserve the earlier manual mode and document unsupported OS/device combinations.
- Establish durable signing identities, protected build secrets, dependency inventories, checksums, reproducible release notes and previous-version rollback. Test GitHub Pages links and mobile layouts before calling a release ready.

**Exit** — Publish a per-platform support matrix backed by measured tests. Obtain Hassan's approval before distributing a new release or changing public downloads. Keep known limitations and rollback links alongside each package.

## Decisions awaiting hardware or approval

- **Capture** — Keep JPEG as the default while the test stream meets the reference target. A MediaCodec and desktop decoder trial needs a representative Android encoder, a real thermal baseline, codec licensing review and a compatibility decision before shipping. Promotion to 1080p or 60 fps depends on those measurements.
- **Linux** — Validate Ubuntu and Debian on physical hardware before adding Fedora packaging. Verify Wayland, assistive technology, a signed boot chain and the actual reboot. The DEB contains the privileged helper. The portable path runs as a normal user without setup rights.
- **Trust** — Pairing challenges rotate per connection. A remembered pairing remains until replacement or explicit revocation. A future timed expiry policy needs a chosen lifetime and a migration notice. No unattended capture is permitted. Keep optional cross-device authentication in the browser.
- **Input and media** — Check real multitouch, stylus pressure and monitor mappings through the desktop's tablet controls. Confirm playback latency, app and game recognition, multiple consumers, long calls and sleep on the target hardware.
- **Windows** — Use existing virtual devices until hardware and license tests justify a separate signed driver. A physical Windows 11 client, driver removal review and signer approval are prerequisites for distribution. Keep manual IP selection available.
- **Release** — Preserve the last approved pair. Require hardware acceptance, controlled signing, a real previous-version upgrade and rollback, and explicit authorization before updating releases or public downloads.

## Working order

1. Land v0.2 capture changes and v0.3 Linux adapters together, then run [the Linux reference test](LINUX_AV.md).
2. Fix the first failing physical measurement and record the comparison with the current alpha. Leave hardware-only checks pending until measured.
3. Build the desktop experience and trusted-device migration, then expand peripherals independently behind explicit controls.
4. Maintain [security guidance](SECURITY.md), [hardware checks](HARDWARE.md) and the [evidence log](PROGRESS.md) alongside each change. Revert an adapter or codec independently if it regresses core video calls.
