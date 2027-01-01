# PocketBridge delivery plan

**Goal** — Share individual phone peripherals with a computer over its existing local connection. Keep mobile internet usable during USB tethering. Start with a Linux reference setup and test other systems independently. All entries below are targets. See PROGRESS.md for evidence.

## Product contract

1. Connect by USB tethering or a trusted local network. Pick the PC interface explicitly. No account, internet relay, route changes, ADB or root on the phone.
2. Start the receiver as an ordinary user. Show the phone address and a short-lived pairing credential on the computer. Reject other senders while sharing.
3. On the phone select camera, microphone and/or motion. Request only the chosen permissions. Show live state, local preview and a single stop control. Never silently restart capture after disconnect.
4. On the computer show live preview, audio level and numeric sensor readings. Expose optional OS devices to third-party applications. A preview alone does not qualify as webcam compatibility.
5. Close streams on stop, navigation, error or connection loss. No media files, analytics or secrets in URLs or logs. Keep privileged driver installation a separate explicit action.

## Platform matrix

| Surface | First implementation | Native follow-up | Required evidence |
|---|---|---|---|
| Linux | Python receiver, loopback dashboard, v4l2loopback, PipeWire Pulse interface | signed packages, user service | Ubuntu and Fedora, Wayland, OBS and a browser call |
| Windows | same receiver, OBS virtual camera backend | signed installer, virtual audio cable integration | Windows 11, Teams and OBS |
| macOS | same receiver, compatible OBS camera backend | notarized app, Core Audio routing | Apple Silicon, camera permission and FaceTime test |
| Android | foreground HTTPS page in Chrome | Kotlin CameraX, AudioRecord, SensorManager | real USB tether plus mobile data and hotspot |
| iOS | foreground HTTPS page in Safari | Swift AVFoundation and Core Motion | user gesture permissions, Personal Hotspot and Wi-Fi |

Browser support, virtual hardware support and USB network reachability are separate checks for every pairing. Mark unavailable sensors and transports explicitly. Test phone-to-host routing before promising USB on any OS. Provide a Wi-Fi fallback when tether isolation prevents it.

## Architecture and decisions

Use a shared browser sender and Python receiver for the first vertical slice. This makes the same protocol testable on all targets without maintaining five native UIs. Keep the network protocol independent of Python. Reassess Rust and native apps after profiling. Use HTTPS with a trusted server certificate and authenticated WSS for local transport. Isolate the dashboard on loopback. Bound message sizes, validate types and drop stale samples under load. Keep virtual devices behind optional adapters. Start with JPEG, mono PCM and timestamped motion as a debuggable baseline. Benchmark against WebRTC video and Opus before committing to production codecs. Do not introduce public discovery or relay services.

## Milestones and exit tests

| Milestone | Work | Exit test |
|---|---|---|
| M0 · Scope | platform matrix, risks, security boundary, test plan | maintained roadmap and progress log |
| M1 · Link | interface selection, TLS, pairing, session lifetime, simulator | wrong, expired and reused credentials fail, second phone rejected, disconnect frees session, normal tether traffic survives |
| M2 · Video | front/rear capture, scaling, preview, virtual camera | valid frames in two independent desktop consumers, malformed input rejected, unplug releases camera |
| M3 · Audio | audio worklet, level meter, Linux source, device cleanup | audible test recording, no feedback or residual modules, voice stays synchronized for 30 minutes |
| M4 · Motion | acceleration and rotation with units, unavailable states, local subscription | compare motion against stationary baseline and controlled rotation, validate timestamps and denied permissions |
| M5 · Distribution | cross-OS CI, packaging, diagnostics, upgrade guide | clean install and uninstall on each supported host, record actual versions and limitations |
| M6 · Performance | rate adaptation, codec comparison, battery and thermal profiling | measure p50/p95 latency, FPS, bandwidth, CPU, power and drops while downloading over tether |
| M7 · Native clients | remove manual certificate setup with QR-pinned identity, secure keystores, revoke trust, per-session consent | pair on fresh devices, reject impersonation and revoked peers, verify screen lock behavior |
| M8 · Extensions | separately consented touchpad, gamepad, GPS, speaker, file transfer, display | each has platform-specific permission review, stop control, automated tests and rollback |

**MVP gate** — M1–M4 working together on a physical Linux and Android pair with simultaneous tethered internet. Other combinations remain experimental until their own checks pass. Release targets are 720p30, video below 150 ms and audio below 100 ms on USB, motion at 50 Hz when available. Publish measurements before claiming support.

## Verification and recovery

- Automate parser boundaries, transport authentication, simulated media, session cleanup and adapter failures. Run on Linux, macOS and Windows. Keep optional drivers out of baseline CI.
- Record OS, browser, driver, network mode and phone model for each physical test. Compare connectivity before, during and after sharing. Test cable removal, hotspot isolation, camera contention, denied permissions, locked screen, rotation and slow consumers.
- Treat pairing credentials, captured media and sensor data as sensitive. Test hostile origins, replay, oversized messages and inactive sessions. Stop capture on errors, release devices and require fresh consent.
- On a regression disable just the affected adapter, preserve preview and document the last working configuration. Track test evidence and pending work in PROGRESS.md with each milestone.

## Development and release decisions

Hardware acceptance is deferred to Hassan. Continue software implementation and automated testing independently. Keep distributable builds for all platforms, installers, APKs, release uploads, download pages and GitHub Pages deployment on hold until software development is finished and Hassan explicitly approves those steps. Software verification is separate from physical device acceptance. Track both in PROGRESS.md.

### Preview implementation notes

[Software status](PROGRESS.md) records the implementation against each stage. The default phone capture profile is 640 × 480 with opt-in 720p on Android and the web. Production codec selection remains open. Native trust is session-oriented. No saved credential requires a keystore in this preview. Stop and restart the temporary receiver to rotate its certificate. Reassess keystores and revocation before adding remembered devices. The display extension mirrors an existing source.
