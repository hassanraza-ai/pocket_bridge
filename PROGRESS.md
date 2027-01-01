# PocketBridge software readiness

Source preview for supervised testing. No physical phone, USB tether, internet concurrency, battery or long-call results have been recorded. [Alpha packages and setup](docs/README.md) are for supervised testing only.

## Automatic USB tethering on Linux and Android

The [tested source](https://github.com/hassanraza-ai/pocket_bridge/commit/a54ff7a3d78b7beb54cd8707502d36ebde7ce1bed346ca2e92154dc3098b9493) adds [optional trusted reconnection](TETHER.md). The [Android 14 test](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53108077200/job/164455642692) used the installed DEB and APK. The receiver ran with an empty executable search path for the tether case. The harness used ADB to manage the emulator, with no ADB tunnel for tethering. The first pairing entered the QR payload manually and tested code rejection. The simulated adapter disappeared and returned with a changed IPv4 address. The second Android invocation received neither the code nor the pairing address as arguments.

| USB tether test | Observed result |
|---|---|
| Initial session | 9 emulated JPEGs, battery reading, stop and code rotation |
| Trusted reconnect | Authenticated idle connection, no readings until Start sharing, then 12 JPEGs and a battery reading |
| Concurrent traffic | A public HTTPS request completed during each stream. The VM's primary route was unchanged. |

The emulator sits behind NAT. The test harness relayed the Linux gateway's signed datagram to the guest's UDP listener and checked rejection of a modified address. This checks discovery processing and authentication. Physical phone delivery to UDP 38441 still needs verification.

In a separate [isolated routing test](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53107462998/job/164453721429), the simulated PC had a single interface and one default route through a simulated phone. It received 17 JPEGs while five requests reached an isolated upstream server through that gateway. No real mobile carrier was involved. [Linux receiver checks](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53108798718/job/164457860375) passed 58 tests, including rejection of reused proofs and pre-start sensor data.

The test ZIP from [run 53108077200](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53108077200) has SHA-256 `ca46416845bf79bc8e96f33308378ddb03e4c9480d29c8bf511ed2ea8218ed48`. The APK and DEB from this archive are now available in [v0.1.1-alpha](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.1.1-alpha).

## Direct USB test evidence

The [Android 14 emulator run](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53091255084/job/164403084405) tested [revision 8f34345](https://github.com/hassanraza-ai/pocket_bridge/commit/8f3434588d208bb95160e7edba94f468e709faf3ed08c538bc86a39d187ffad3) against the installed x86-64 Linux test DEB. Instrumentation entered the QR payload manually on an emulator with camera permission granted. Each path rejected an incorrect code, accepted the valid code, showed battery telemetry, delivered 12 emulated JPEG frames and rotated the code after stop. The harness verified tunnel cleanup before the private-IP run and again at exit.

| Transport | Phone endpoint | Result |
|---|---|---|
| Direct USB using ADB reverse on an emulator | 127.0.0.1:8443 | Passed |
| Virtual private network with no reverse tunnel | 192.168.42.10:8443 | Passed |

The [desktop and browser checks](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53091255132) passed, including a separate Linux virtual webcam check at 640 × 480 and 1280 × 720. [Android JVM checks](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53091255076) passed. These tests leave physical cable negotiation, optical scanning, tethering with mobile data, real camera quality and performance unverified.

See the [setup guide](USB.md) for temporary test artifacts. The ZIP from this run has SHA-256 `cc049c816bb9b66fb9708e6293b6c050c489cc0749a6c9eddf50221ea181665a`. These older tunnel-only test artifacts are superseded by the tether release.

## Phone feature matrix

| Capability | Browser | Android source | iPhone source |
|---|---|---|---|
| Pairing | Trusted HTTPS, QR address, one-use code | Pinned QR or manual address and code | Pinned QR or manual address and code |
| Camera | Front and rear, 640 × 480, optional 720p | CameraX, 640 × 480, optional 720p | AVFoundation, 640 × 480 |
| Audio | AudioWorklet | AudioRecord | AVFoundation |
| Motion | DeviceMotion where supported | SensorManager | Core Motion |
| Location and battery | Browser and OS dependent | Separate opt-ins | Use browser where supported |
| Touchpad | Per-session PC approval | Per-session PC approval | Use browser |
| Gamepad, files, mirrored screen and PC audio | Separate opt-ins | Use browser | Use browser where supported |

All phone clients require foreground operation. Every optional output depends on the receiving OS and its installed drivers. Use the [setup guide](README.md) and [hardware checklist](HARDWARE.md).

## Alpha package evidence

[Build run 53086932403](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53086932403) passed with source revision `4f4d17c570e30777484f1995e28691bf635f6aedf9a8e3e03446871023797f5f`. The Windows portable and installed binaries, installed Debian package and extracted AppImage served their HTTPS phone UI, dashboard and pairing QR on loopback. The AppImage runtime also launched with extraction mode. The jobs exercised Windows and Debian removal. The Android release APK passed v2 and v3 signature verification and package checks. The [receiver suite](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53086689544) passed on Linux, Windows and macOS with simulated browser and Linux virtual device checks. No testing on user hardware is implied.

The signing certificate SHA-256 fingerprint for this alpha APK is `dabd95644f216a3b741420b7cc0be81a2945ee39c70a097d7ad6cb72983fbbb2`. The key was disposable. A new build will have a different signing identity. Do not substitute a later artifact for this one.

## Current software evidence

The [receiver revision](https://github.com/hassanraza-ai/pocket_bridge/commit/2d14263b7b99e7c36c54e2285300c988f605a5c6eb2a7a00e94cef57ad64a180) includes the desktop, browser and optional Linux camera selection changes.

- [Ubuntu](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844428) and [Windows](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844342) passed 48 receiver tests each, including the temporary-certificate TLS handshake. The local read-only run passed 47 tests without that filesystem-dependent case.
- [Browser integration](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844247) passed using Chromium and WebKit on Linux. Chromium exercised HD, simulated motion and location, transfer of a generated file, controller approval, screen and audio sharing, and disconnect cleanup. WebKit exercised generated camera capture and denial. The [separate X11 check](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53076527843) exercised pointer events in an isolated virtual display.
- [Linux virtual devices](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844476) returned a generated 500 Hz tone through PulseAudio. FFmpeg read 640 × 480 and then 1280 × 720 from the same nonexclusive node across two sessions. A separate exclusive node passed a single 1280 × 720 session. [PipeWire](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844410) also passed audio readback and cleanup.
- [Android JVM tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53077505190/job/164359242794) passed with the HD changes. [iPhone SDK type checking and wire tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53074715918) passed on the Swift sources. No native app was installed.
- The [macOS receiver check](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844396) passed. Desktop packaging in this alpha covers Linux and Windows only.

Linux camera caveat — The [initial reconnect test](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53077505023/job/164359242307) could not reopen an exclusive capture node. [The permissions check](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53077703344/job/164359889970) showed the runner retained write access. See [the upstream issue](https://github.com/letmaik/pyvirtualcam/issues/61). Choose a nonexclusive node for repeated sessions when supported. The receiver never changes kernel module settings.

## Roadmap decisions and open gates

| Stage | Delivered in source | Remaining evidence or decision |
|---|---|---|
| M0–M1 | Platform matrix, [trust review](SECURITY.md), IP selection, TLS, pairing, session cleanup | Physical USB reachability and continued mobile data |
| M2–M4 | JPEG, PCM, motion, dashboard, optional drivers, local motion feed | Two real video consumers, permission behavior, sensor calibration and 30-minute audio sync |
| M5 | OS checks, diagnostics, [upgrade and rollback guide](OPERATIONS.md) | Alpha packaging approved. Validate clean installation and removal on physical systems. |
| M6 | Adaptive and HD profiles, bounded device queues, [timing and codec probes](PERFORMANCE.md) | Actual end-to-end latency, power, heat and clock drift. There is no drift correction. |
| M7 | Android and iOS client source with per-process identity and explicit pairing | Device acceptance pending. No long-term trust is saved, so remembered-device keystores and per-device revocation are deferred. |
| M8 | Opt-in touchpad, gamepad, GPS, speaker, files and screen mirroring | Real device drivers, source picker and permission tests. No independent extended monitor. |

## Earlier evidence by development stage

Test counts and status notes below refer to their original revisions. Use the current evidence above for the latest status.

Eight Python unittest cases passed in a Linux cloud session using Python 3.12, aiohttp 3.14.5 and Pillow 13.0.0. Tests used local WebSockets with synthetic JPEG, PCM and JSON payloads and mocked outputs. The test runner loaded files in memory in the read-only workspace. Node syntax checks passed for all three scripts. Browser launch was blocked locally by the read-only temporary directory.

[GitHub Actions run 53066438891](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53066438891) passed the receiver suite on Ubuntu and Windows. The Chromium smoke test passed on Ubuntu with a loopback TLS server, simulated camera, continuous test tone and synthetic motion. It checked permission denial, pairing, rendered frame width, a nonzero audio meter, motion display and desktop stop. These tests exercise simulated inputs without installed virtual devices.

[Cross-platform receiver suite](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53066978022) passed on Ubuntu, Windows and macOS. This is a receiver test, without native Windows or macOS virtual device drivers.

[Mobile browser checks](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53068583001/job/164330500891) passed on a Linux runner with touch-enabled mobile viewports. Chromium tested permission denial, fake camera, audio, synthetic motion, desktop stop and automatic capture shutdown after missing acknowledgements. WebKit tested camera denial, a generated canvas video stream and stopping from the phone page. Both confirmed that tracks ended. Browser emulation cannot establish real mobile hardware, Safari permission behavior or USB routing. The [same run](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53068583001) passed the updated heartbeat tests on Linux and Windows. See the run for current macOS status.

## Linux virtual devices

[Ubuntu runner evidence](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53066788568/job/164324637056) — the PulseAudio source returned a synthetic 500 Hz tone at amplitude 10000 and disappeared on stop. FFmpeg captured a 640 × 480 frame from v4l2loopback at /dev/video42 with center RGB (19, 190, 39) for input (20, 190, 40). The tests used actual Linux virtual devices with generated inputs. The separate browser test passed in the same run. Real phones, tethering and long calls remain untested.

[PipeWire runner evidence](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53066978022/job/164325257396) — PipeWire 1.0.5 via pipewire-pulse also returned the 500 Hz tone at amplitude 10000 and passed source cleanup.

## Physical acceptance record

Use [the checklist](HARDWARE.md). Hassan will test physical devices separately. No physical results have been recorded.

## Concurrent stream baseline

Run `python stream_load.py` for a 30-second local transport check. In the Linux workspace the dashboard socket received 450/450 synthetic JPEG frames (139124 bytes per frame), 1500/1500 silent PCM blocks and 1500/1500 motion samples in a single paired session. This is a loopback throughput check without TLS, physical adapters or browser rendering. It does not measure USB throughput, end-to-end latency or A/V synchronization.

## Native Android

[Android source](android/README.md) includes foreground capture, QR certificate verification, one-use pairing, permission handling and per-session stop controls. The desktop QR adds a public certificate fingerprint. The browser still needs normal HTTPS trust. Persistent trust is optional only in the Android automatic tether mode. JVM checks and hardware acceptance are separate. No APK or release was created.

The desktop option `--ephemeral` generates a per-process leaf certificate for the pinned native client. Browser trust is unchanged. Fifteen receiver tests ran in memory on Linux. The separate TLS handshake test requires temporary file access and runs in CI.

[Android JVM run](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53072138466) compiled the Kotlin source and passed the original private-address and certificate fingerprint tests. Later changes add a loopback TLS server suite. JVM results do not validate Android hardware or an installed application.

[Expanded Android JVM run](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53072510979) passed with six tests covering QR parsing, certificate fingerprint matching and a loopback TLS server. The client accepted the scanned certificate and rejected replacements, hostname mismatches and expired leaves before sending HTTP requests. [Windows receiver checks](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53072323901/job/164342438554) passed all 16 tests including ephemeral TLS handshakes. These are software checks only.

## Touchpad

Implemented opt-in browser pointer sharing and separate dashboard approval, with desktop and Linux uinput adapters. Twenty in-memory tests passed on Linux, including default-off, stale requests, malformed input, revocation and dashboard closure. The tests used a mock pointer. Actual system input, device permissions and desktop behavior remain unverified.

Android now includes the same touchpad controls and protocol. A separate CI workflow exercises the desktop pointer backend on a disposable Xvfb display. This does not validate Wayland, Windows or macOS mouse permissions.

## Foreground readings

Optional location and battery sharing for browser and Android clients. Approximate mode reduces precision on the phone before transmission. Session cleanup, validation and exclusion from the motion-only feed are covered by receiver tests. Physical accuracy and sensor availability remain unverified.

[Touchpad browser checks](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53073099625/job/164344946113), [Android packet tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53073193083) and [isolated X11 movement, clicks and scrolling](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53073267074) passed. No physical pointer was used.

The dashboard now has a five-second motion trace with selectable axes, automatic scaling, gap handling and cleanup.

## iPhone client

The SwiftUI source and project specification cover foreground video, microphone and motion with scanned certificate verification. SDK type checking and protocol tests are tracked separately from device tests. No iOS distribution artifacts were created.

[The iPhone SDK type check](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53074715918/job/164350217751) passed for the initial native Swift sources. [Android JVM checks](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53074818470/job/164350546684) passed with manual pairing support. The manual address includes the public certificate fingerprint and excludes the one-use pairing code. The receiver clears the field after pairing. Neither app has been exercised on physical hardware.

## Browser file transfer

Opt-in, two-way file relay for one desktop tab and one phone browser. Twenty-eight in-memory tests passed on Linux. Tests cover both directions, cross-role token rejection, user refusal, size and filename rules, exact chunk boundaries, and disconnect cleanup. A browser smoke test checks a synthetic 65,792-byte file against the saved bytes.

The [motion graph browser test](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53074232464/job/164348646909) passed.

## Screen and audio from the PC

Opt-in, dedicated WebRTC sessions for browser screen mirroring and audio playback. The desktop controls source selection, the phone controls unmuting and the receiver routes one offer and answer per session. Thirty-two in-memory tests passed on Linux, including disabled mode, stale and repeated offers, isolation from other features and disconnect behavior. Real device audio routing and browser capture permissions remain unverified. Display mirroring does not provide an independent extended monitor.

## Browser controller

Forty Linux in-memory tests passed, covering gamepad input before consent, stale approval, loss of the owner, the 500 ms report timeout, cross-mode rejection, malformed packets and Linux/Windows adapter mappings with mocked device libraries. The Chromium test now selects the camera preview explicitly because the phone page also has a remote screen player. Driver compatibility and real device ergonomics are unverified.

## Load and backpressure

[Loopback measurements and codec comparison](PERFORMANCE.md) cover three 30-second trials and four FFmpeg encoder settings. Forty-two in-memory tests passed on Linux after adding isolated output queues, including slow-camera and stale-audio cases. The [isolated pointer test](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53076527843) passed after the shared input consent refactor.

Earlier browser checks failed. Camera assertions now select the local preview directly. Pre-pairing file selection now retains a File object instead of relying on a second input's FileList after the original is cleared. A new assertion checks the selection before an offer.

The [browser rerun](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53076964471/job/164357495131) passed with camera preview, byte-for-byte file transfer, gamepad approval and revocation, generated WebRTC screen and sound, audio-only track isolation and WebKit capture. [Windows](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53076964471/job/164357495159), [Ubuntu](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53076964471/job/164357495140), [Linux virtual devices and codec probe](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53076964471/job/164357495307) and [PipeWire](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53076964471/job/164357494826) passed at the same revision.

## Review of connection limits

Added a cap on pending pairing attempts, a bounded sender close wait and separate browser permission policies. Forty-five local tests passed including oversized-frame disconnect and credential rotation. The temporary-file TLS handshake test also runs on the hosted OS matrix.

## Optional HD

Browser and Android senders can select 1280 × 720 while retaining 640 × 480 by default. The receiver rejects mid-session format switches. Forty-seven in-memory tests passed on Linux. [The 30 fps synthetic load check](PERFORMANCE.md#optional-720p-stress-test) delivered all generated packets on loopback. No hardware frame rate is implied.
