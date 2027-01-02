# PocketBridge software readiness

Source preview for supervised testing. Physical phone, USB cable, carrier internet, battery and long-call checks remain open. [Alpha packages and setup](docs/README.md) are for supervised testing only.

## Studio 0.7.0-alpha prerelease

The [matched Studio build](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53305178217) passed on Android 14, Linux x86-64 and Linux ARM64. Both DEBs installed cleanly and launched Flutter with the standalone Rust receiver. Package and dependency checks excluded Python from the runtime. The emulator exercised picker restoration, battery sharing, standby, resume and disconnect. It sent a key from Flutter, switched to standby, selected the same controls again and received another acknowledgement without a second approval.

The [receiver checks](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53305598112) exercised XTest, approval reuse, sensor revocation, two-way text transfers, radio commands, refusal of outbound sharing and replay rejection. A virtual network check decoded the actual QR and rejected a stale approval. Traffic reached a simulated upstream through the virtual phone while the connection was active. This used private LAN mode on virtual Ethernet. USB hardware discovery and carrier data remain unverified.

The [virtual call tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53305271010) fed synthetic 1280 × 720 JPEG frames and mono PCM into the Rust receiver. In five seconds of Chromium measurement on each sound server, PulseAudio and PipeWire both recorded 30.0 distinct fps, a 35 ms 95th percentile frame gap and audible signal. Both receiver queue drop counters were zero in the final sample. This short check does not establish sustained performance on physical hardware.

See [Studio setup](STUDIO.md) and the [hardware checklist](HARDWARE.md). Physical USB pairing and reconnect, Wayland portal consent, uinput gamepad and stylus behavior, Sway display capture, phone audio routing, Bluetooth accessories, device setup, long calls and battery use still need testing. [Public packages and checksums](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.7.0-alpha) are available for hardware testing.

## Historical public prerelease · v0.5.0-alpha

[Downloads](https://hassanraza-ai.github.io/pocket_bridge/) · [Versioned assets](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.5.0-alpha) · [Checksums](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/SHA256SUMS) · [Exact source revisions and builds](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/TEST-MANIFEST.json)

The [publication workflow](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53234544173/job/164855274397) verified build identities, archive digests and package formats, then compared all 15 public downloads byte for byte with the staged files.

The APK and x86-64 DEB are the pair from [the USB and Android tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233314935/job/164851249702). The public filenames include the version. Each file was copied directly from its tested build. The new Android test signature can require removal of a previous test installation, which clears saved pairing. [Setup and rollback](docs/README.md) are available for every platform.

| Package | Automated checks |
|---|---|
| Android 8+ APK | [JVM checks](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233001341), Android 14 emulator instrumented QR callback, IP change, call and document data, BLE denial, selected files and text, slide commands and input. APK signature and version code 3 verified. |
| Debian and Ubuntu x86-64 | [Installed Linux desktop](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233315078), upgrade and removal, approval and lock cleanup. See the browser results below. |
| Linux ARM64 | [Native ARM64 runner](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233314900) installed and removed the DEB, imported the GTK panel and exercised the packaged receiver and AppImage. Physical ARM devices and virtual drivers remain untested. |
| Linux x86-64 AppImage | [Portable build](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233314949) checked the pinned runtime, extraction, HTTPS page, QR and dashboard. |
| Windows x64 | [Portable EXE and setup](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233001180) tested inventory, local HTTPS and dashboard, clean install, reinstall and removal with a user file preserved. Binaries are unsigned. |
| macOS | [Apple silicon](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233592476/job/164852164003) and [Intel](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233592476/job/164852164085) terminal receivers were extracted, checked for architecture and exercised over loopback. No Apple notarization or physical camera or microphone test. |
| iOS | [Swift and iPhone SDK](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233001179) and [Xcode builds](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233592476/job/164852163837). An unsigned device build compiled. The public ARM64 archive is for Simulator only. Device signing and physical testing remain open. |

[Receiver checks](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233001240) passed on Ubuntu, Windows and macOS. The [hardware checklist](HARDWARE.md) still applies.

### Packaged x86-64 DEB measured through Chrome

Both runs used generated 1280 × 720 motion and alternating tones for about 20 seconds, with upstream network requests in parallel. Each measured 602 distinct frames. The five-second independent call check also saw 50 audible probes out of 50 in each run.

| Server | FPS | 95th percentile frame gap | Audible samples | Steady video / audio drops | Upstream requests |
|---|---:|---:|---:|---:|---:|
| [PulseAudio](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233314935/job/164853526443) | 30.03 | 36.8 ms | 200/200 | 0 / 0 | 199 |
| [PipeWire-Pulse](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53233314935/job/164853526457) | 30.01 | 35.8 ms | 200/200 | 0 / 0 | 195 |

These are automated measurements in disposable environments. Carrier data, real camera cadence, temperature, BLE accessory compatibility and sustained call quality still need physical validation.

## Earlier Android and Linux development pair

Use [the native desktop guide](DESKTOP.md) with the matching test packages. The [staged plan](PLAN.md) records what is still gated by the operating system, physical testing or release approval. These results do not apply to the published alpha.

[Matched APK and DEB test ZIP](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481383/artifacts/18406604858) · [Package source 13dd737](https://github.com/hassanraza-ai/pocket_bridge/commit/13dd7371a03f3fcf617089180557c1c80f719530c7867c318f09f42cc757159b) · [Android emulator and package verification](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481383/job/164600885144)

GitHub sign-in is required. This temporary test ZIP expires January 15, 2027 at 14:58 UTC. Check the ZIP and each extracted file. The APK uses a temporary test key. A signature conflict can require removing the old test app, which clears pairing. The DEB uses the existing desktop2 version. Close PocketBridge first and use APT's `--reinstall` option if that version is installed. [Removal and recovery](DESKTOP.md#pairing-and-removal)

```
f68807ffc61c2473f0aa09cd118a44f43399f91302258c82672218e37fbed05f  PocketBridge-Linux-AV-preview.zip
7deff193e26ececb2d67ad653c7406d13679e33daaf083dd69249556367499be  PocketBridge-USB-test-linux-x86_64.deb
55ea8590a48014cd58c9b2579013e0ba71a8e2e60e8e3b3790c32c166122604c  PocketBridge-USB-test-android.apk
```

### Software evidence

| Scope | Result |
|---|---|
| [Linux receiver](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481313/job/164600885103) | The package source completed a 119-test run without failures. At 1543092, [Linux](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154945018/job/164602344090) and [Windows](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154945018/job/164602344311) ran 122 tests including empty files through 32 MiB, changed source size and UTF-8 preview boundaries. Linux skipped the isolated keyring test in this suite and ran it separately in the installed desktop job. Windows skipped eight tests. Coverage includes pending invitations, access revocation, output failures, restricted input, radio reporting and file cancellation, corruption, no-overwrite, disk-full and pause tests. [Windows receiver](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481313/job/164600885048) and [Android unit tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481424/job/164600885259) passed. No Windows device or macOS acceptance is claimed. |
| [Installed Linux app](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481295/job/164600885072) | Disposable VM installation and upgrade, setup cancellation, live call diagnostics, speaker, text preview, simulated Bluetooth discovery and hotspot status, input, lock and sleep cleanup, private adapter selection and return to USB. |
| [Android 14](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481383/job/164600885144) | Emulator pairing with the QR callback, audio playback, BLE denial, unknown hotspot status, document rotation, freeze and resume, desk readings, upload, download, text, slide commands, tap and typing. File tests use generated local documents and injected picker results. They do not cover each external storage provider. |
| [Android 16](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481332/job/164600884787) | Registered, received and stopped the platform tethering callback twice without changing tethering. The callback describes the phone's reported interface state. No mobile data service was exercised. |
| [Trusted LAN](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481347/job/164600885329) | Three isolated network namespaces. One selected private adapter received a pinned WebSocket, the other could not connect. Approval and ping succeeded. The receiver exited on disconnect and on address removal while the simulated USB route stayed unchanged. |
| [Sway compositor](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53152311560/job/164594037221) and [Android viewer](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53152311560/job/164594037114) at 3371fef | Red and blue applications occupied independent outputs. Three sizes and restoration passed. The phone saw the blue window, rotated its view and stopped. The stream sent 23 frames. Layout and route were restored. |
| [Virtual input readback](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53153610860/job/164598149938) at c7ef7d7 | Linux observed press and release for each of four slide keys and four media keys, plus mouse, keyboard, gamepad and pen checks. [Android to X11](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53153611009/job/164598150689) verified the slide sequence in a focused application. |

### Browser camera and microphone

At 13dd737, the [PulseAudio](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481316/job/164600885108) and [PipeWire-Pulse](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481316/job/164600884840) source runs each delivered 602 distinct 1280 × 720 frames in about 20 seconds, 200 audible probes and 154 concurrent upstream requests. Firefox also captured both devices in the PulseAudio run.

The matching DEB was extracted in two fresh VMs. Chrome consumed both virtual devices while the test sent upstream requests over a simulated tether.

| Packaged Linux backend | Distinct frames in 20 seconds | Measured fps | 95th percentile frame gap | Audible probes | Steady camera / audio drops | Requests |
|---|---:|---:|---:|---:|---:|---:|
| [PulseAudio](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481383/job/164603410641) | 602 | 30.00 | 36.1 ms | 200/200 | 0 / 0 | 199 |
| [PipeWire-Pulse](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53154481383/job/164603410649) | 602 | 30.01 | 36.2 ms | 200/200 | 0 / 0 | 153 |

The separate five-second call check saw 30.00 and 29.99 fps respectively, with all 50 audio probes above the threshold in each run.

These tests use generated moving images, alternating tones and a virtual network. They measure software performance. A physical camera and cellular internet still need testing. The [hardware checklist](HARDWARE.md#native-development-pair) covers optical pairing, 30-minute calls, battery and heat, real radio accessories, simultaneous hotspot and mobile data, document providers, desktop applications and access point behavior.

## Earlier pairing, call checks, phone radios and document camera

[Matched APK and DEB test ZIP](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53150230782/artifacts/18406122317) · [Source 2c5ba28](https://github.com/hassanraza-ai/pocket_bridge/commit/2c5ba28281b171f0b41a0be5c2a065ecbb061ab7cd49a0ff13d668920670708b) · [Android and Linux job](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53150230782/job/164587538433)

Sign in to GitHub. This test ZIP expires January 15, 2027. A new temporary key can require uninstalling the old test APK, which removes saved pairing. The Linux x86-64 DEB still uses the desktop2 test version. If already installed, close the receiver and use APT's `--reinstall` option for the matching file.

```
7d5f7b689f8e20712dfb466336f06180d62c0aa81f96741c802e4b4ac81a5724  PocketBridge-Linux-AV-preview.zip
53917589d38c1bc251558c01e358bdf11ffccf6ca53e89728a86f3e1b4fd2251  PocketBridge-USB-test-linux-x86_64.deb
4dfa44dff78376c7297ea13b09a70602d8f4648535465ff65d993cc26d5bacbd  PocketBridge-USB-test-android.apk
```

Follow the [native desktop instructions](DESKTOP.md) with matched test packages. These changes are separate from the public alpha. [Development plan](PLAN.md) · [Bluetooth and hotspot limits](RADIOS.md)

| Revision | Automated evidence |
|---|---|
| [b93112b](https://github.com/hassanraza-ai/pocket_bridge/commit/b93112bec947714f189ea13e268c4f3bb8fd6ca57faf3f7feb5daf98a5dfa441) | The [Android 14 emulator](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53148637691/job/164582542079) decoded the native QR through the scanner callback. The private desktop channel approved the request. A separate input grant allowed a tap and a typed draft with Enter to reach an isolated Linux application. The speaker test used manual fallback. |
| [87db95f](https://github.com/hassanraza-ai/pocket_bridge/commit/87db95f32fcae3f624f460bec9ef5669fd1901c0f3b651f9bd39ced65fcf7505) | The [installed desktop](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53149062057/job/164583866700) checked automatic call health and cancellation with a mock child process. The [separate browser probe](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53149062077/job/164583867030) read both virtual devices. |
| [56e338b](https://github.com/hassanraza-ai/pocket_bridge/commit/56e338b1f6f1366ec88a53899c88d8f6af622f5f5f2f7241a7bf71f2ae3b0b56) | The [GTK window](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53149605044/job/164585570965) requested a BLE scan from a simulated phone, selected a fixture, displayed its battery and a hotspot state, then removed the session data. |
| [a63303a](https://github.com/hassanraza-ai/pocket_bridge/commit/a63303a9da2b7aca0d5acbefcaeace0615e147980d19292005ee43df4605cce1) | The [Android 14 emulator](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53149947396/job/164586638086) declined BLE discovery. The PC saw the denial, unknown hotspot status and no call media. With no Bluetooth output available, playback stayed muted. Regular audio playback then worked. |
| [2c5ba28](https://github.com/hassanraza-ai/pocket_bridge/commit/2c5ba28281b171f0b41a0be5c2a065ecbb061ab7cd49a0ff13d668920670708b) | [103 receiver tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53150230739/job/164587538381) passed, including invitation expiry, manual fallback, replay, competing requests, early data, enrollment, call recovery and invalid Bluetooth commands. [Android unit tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53150230744/job/164587538272) include bounded accessory reports and page freeze, rotation and crop controls. |

The [installed desktop](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53150230718/job/164587538073) and [emulator](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53150230782/job/164587538433) repeated pairing, input, radio and audio checks at 2c5ba28. Android exercised rotate and crop, then froze and resumed the page. The receiver verified 1280 × 720 images, identical repeated JPEGs during freeze and continued audio arrivals. This checks stream continuity. Visual alignment and page legibility remain manual.

The [PulseAudio](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53150230712/job/164587538051) and [PipeWire-Pulse](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53150230712/job/164587538275) Chrome runs on 2c5ba28 measured 29.94 and 30.04 distinct fps at 1280 × 720 over 20 seconds, respectively. Both saw audio in 200 of 200 samples, with zero steady output drops. The simulated gateway served 188 and 158 requests during capture. Firefox opened both inputs on PulseAudio. These measurements used generated motion and tones.

The packaged DEB receiver then passed the [PulseAudio rerun](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53150230782/job/164590249212) at 30.03 fps with 200/200 audible samples and 197 upstream requests. The [PipeWire-Pulse rerun](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53150230782/job/164590249269) reached 29.99 fps with 199/199 audible samples and 211 requests. Both ran at 720p with zero steady device drops.

Physical checks still include optical QR scanning, cable and carrier data behavior, prolonged camera speed, thermal behavior, lip sync, supported BLE services, Bluetooth audio latency and disconnect, Android 16 hotspot state while tethering, torch and center autofocus. No virtual result certifies real device performance.

## Earlier mouse and keyboard preview · Android and Linux

[Matched test ZIP](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53144099757/artifacts/18403018937) · [Runtime 6e9d4e3](https://github.com/hassanraza-ai/pocket_bridge/commit/6e9d4e3437a6c3a2f4f0a3758606d9944eeca69f4c7c5fd3be98dd9ea1ee8474) · [Gestures and typing](PERIPHERALS.md#mouse-and-keyboard)

Use this pair for **Mouse & keyboard**. Older builds do not include the new control. Sign in to GitHub and verify the checksums after extraction. The test ZIP expires January 15, 2027. The temporary Android signature may require a fresh install, which clears app data. The DEB still has the desktop2 test version. If you already have that version installed, use APT's `--reinstall` option with the new local DEB and restart the app.

| Test | Observation |
|---|---|
| [Android 14 and installed DEB](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53144099757/job/164568252771) | The emulator selected Call and then Mouse & keyboard. It verified camera and microphone were off. A test harness approved the request through the private channel. A separate X11 window received one click, the exact test line and a separate Enter. The same run also tested audio playback, HTTPS requests during capture and idle reconnect. |
| [GTK approval](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53143788840/job/164567257870) | A synthetic phone requested combined control. The actual GTK button approved it. A second GTK window received text and editing operations, the pointer moved and Stop ended the grant. |
| [Linux kernel input](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53143788861/job/164567257583) | Read back mouse movement, left button press and release, Shift, A, punctuation and the left arrow. This tests the uinput path without claiming Wayland compositor compatibility. |
| [Receiver](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53143788817/job/164567257704) and [Android JVM](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53144099713) | Checks cover wrong-scope and reused approval, invalid packets, no held modifier after simulated failure, drag timeout and separate text and Enter operations. |

| Test file | SHA-256 |
|---|---|
| PocketBridge-Linux-AV-preview.zip | `8d0b058a5cd1847a28c915df95d6a08de269603ef38da9bd8dfadc8af68dea78` |
| PocketBridge-USB-test-android.apk | `5bcaed55f10d12d91056d0191a19f7713f025aa44ffdb2fd88f38c161a46f51c` |
| PocketBridge-USB-test-linux-x86_64.deb | `d86c6e817bd3192b2fdb2d8e46ce21ab8fb55bd34a702757d9b169398a881af4` |

Physical gesture accuracy, keyboard layout behavior, real desktop permissions and latency during a call remain pending. The previous package's camera benchmark below was measured separately.

## Previous matched development packages

[Test run 53140285446](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53140285446) · [Runtime revision 58d8f15](https://github.com/hassanraza-ai/pocket_bridge/commit/58d8f154f01aa3641ce40212494a53799a2e74abda456242ae7e93ac5704ee19) · [Installation](DESKTOP.md)

The temporary **PocketBridge-Linux-AV-preview** archive contains the matched development APK and DEB, checksums, a test manifest and Linux notices. GitHub sign-in is required. This archive expires on January 15, 2027. Android uses a temporary debug certificate. Installing it may require removing a previous test build and pairing again.

| File | SHA-256 |
|---|---|
| Test ZIP | `16ff43880f100787664605afe097ae74e14056869105ffebfb6ced471f3ceff9` |
| PocketBridge-USB-test-android.apk | `945c97a3e5415b31d6079c481657dd33191b3cba1770f7e33429acabe3f486af` |
| PocketBridge-USB-test-linux-x86_64.deb | `8064244ce702fa35071624eb0700bf6828313316b6b1be1bca3e067c2e9799ee` |

[Android 14 emulator](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53140285446/job/164556269519) rejected an incorrect code, then reported 21 camera frames and 375 microphone blocks in its first simulated tether session. It received 210 motion readings before individual revocation and 169 further microphone blocks. After the address change it reconnected to standby and shared again only on user action. Both sessions completed an HTTPS request with the host route unchanged. Frame counts on the emulator establish integration only. The browser benchmark uses a separate synthetic sender.

### Matched package benchmark at 58d8f15

Both jobs verified the SHA-256 digests above and extracted the exact receiver tested with Android. The Android emulator and browser load generator run separately. Each Chrome test opened the Linux camera and microphone for about 20 seconds with routed traffic through a simulated gateway. The table reports distinct 720p frames counted by Chrome.

| Linux audio server | Distinct fps | p95 gap | Audio detected | Routed requests | Steady drops, video / audio |
|---|---:|---:|---:|---:|---:|
| [PulseAudio](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53140285446/job/164558546238) | 30.01 | 35.9 ms | 200/200 | 203 | 0 / 0 |
| [PipeWire-Pulse](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53140285446/job/164558546195) | 30.04 | 37.6 ms | 200/200 | 198 | 0 / 0 |

The largest frame gaps were 45.6 ms on PulseAudio and 47.1 ms on PipeWire-Pulse. Both detected 20 tone transitions. A second five-second Chrome session on each VM also received changing video and 50 of 50 audio samples above the minimum level. The physical camera, phone encoding, carrier traffic, microphone quality, delay, sync and thermal behavior remain unmeasured.

## Linux desktop acceptance in virtual machines

[Desktop guide](DESKTOP.md) · [Compatibility and rollback](SUPPORT.md) · [Physical test sheet](HARDWARE.md)

| Scope | Automated result |
|---|---|
| [GTK and test DEB](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53140285423/job/164556269470) | Installed on Ubuntu 24.04. Checked QR and private connection, simulated setup cancellation and authorization refusal, retry, optional login startup, live sensor summary, coordinate redaction, native speaker removal and application removal. Synthetic package downgrade and upgrade preserved the boot choice and a user file. This fixture uses two versions of the same binary. |
| [Lock and suspend](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53140285423/job/164556269470) | An isolated D-Bus screensaver signal during live capture stopped the receiver, removed the microphone and cleared the preview. Deactivation did not resume sharing. Explicit restart rotated the code. A simulated sleep callback paused pairing. A physical lock, system sleep and multi-seat behavior still need verification. |
| [Firefox readback](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53140659416/job/164557436412) | Firefox 162.0.1 on the PulseAudio VM opened both labeled system devices. It read 31 distinct synthetic frame identifiers at 1280 × 720 and detected audio on 50 of 50 probes. Sampling every 80 ms checks compatibility only. The test used an isolated browser profile with automated permissions and no software browser camera. |
| [Receiver regression](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53140285398) | Linux, Windows and macOS checks passed. The Ubuntu suite ran 90 tests including ten fresh reconnect challenges, stale proof rejection, independent sensor revocation, input release and recovery. |
| [Installer prerequisites](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122199956) | Separate driver helper coverage includes missing dependencies, DKMS, module conflict and rollback. The system audio server, kernel policy and administrator approval remain host requirements. |

## Sensor and authentication previews · v0.7 and v0.8

- [Android sensor controls and confirmation](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53126729883/job/164513907137) ran on a fresh Android 14 emulator. The instrumentation required an unavailable biometric to prevent the requested save. The subsequent explicit test paired through the normal flow. A separate test exercised audio playback and mute. Keystore migration, recovery, revocation and idle reconnect also passed.
- [Offline consumers](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53126121908/job/164512033178) received synthetic readings in an isolated network namespace. Position crossed the date line and motion changed from stationary to a known tilt. Both views reset stale samples and exited on revocation. [Usage and privacy](SENSORS.md).
- [Android unit tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53126340752) cover the optional save check, including expiry, replacement, denial, cancellation and one-time use. A real enrolled biometric and cross-device passkeys on supported sites remain manual. No PC login settings were changed. [Scope and recovery](AUTHENTICATION.md).

## Platform and distribution checks · v1.0 preparation

- [Windows Server 2025](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53126538579/job/164513298808) verified the portable executable and per-user installer, including the no-driver case. TLS, phone page, QR and dashboard passed before and after reinstall. Uninstall preserved the user test file. No compatible virtual camera or cable was installed. Device selection tests used simulated entries.
- [Public download verifier](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53140444670/job/164556754735) matched the existing page at widths of 360, 390, 768 and 1440 pixels, followed the setup controls and checked eight anonymous downloads against the sizes and SHA-256 digests of the two approved prereleases. The development test artifacts are separate.
- Pending approval are a signing identity, release packages, public download changes and any computer authentication experiment. [Hardware acceptance](HARDWARE.md) remains open, including real phone throughput, call delay and sync, mobile internet, Wayland, Windows 11 and enrolled biometrics. These previews do not establish v1.0 release readiness.

## Android and Linux peripheral preview · v0.6

[Setup, permissions and wire formats](PERIPHERALS.md) · [Android instrumentation and Linux package run](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53124340731)

- [PulseAudio and PipeWire-Pulse](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53124044048) routed an isolated left-channel test tone to a temporary sink. Both reported zero queue drops, rejected stale approvals, preserved the default output and removed the sink.
- [Android 14 emulator](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53124340731/job/164506499017) received nonzero stereo samples from the installed Linux receiver after approval and unmute, then muted and disconnected. [GTK under Xvfb](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53124818434) exercised speaker approval and removal.
- [Real Linux input event readback in a disposable VM](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53124818362) verified touchpad, gamepad and pen events, including pressure and button releases. [Android JVM tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53124818404) cover packet encoding and dead zones. [Receiver tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53124818406) exercise approval binding, malformed input and the pen timeout.
- Pending on hardware are playback latency and channel quality, phone touch and stylus behavior, app recognition, Wayland access, display mapping and real tethered calls. No release or driver installation on a personal computer is implied.

## Earlier Linux desktop and trusted device preview

[Install, pair and manage the app](DESKTOP.md) · [Desktop test package workflow](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122931919) · [Runtime revision bd58587](https://github.com/hassanraza-ai/pocket_bridge/commit/bd5858788255133fad5d4d7273e665c22a6e599e6e6dd206cea6af44d8c53c6c)

The native GTK desktop is in the development DEB. Public v0.1.1-alpha downloads still use the earlier receiver. The desktop runs as a regular user and communicates with its own receiver through an inherited Unix socket. It supports camera and microphone setup, separate login and camera startup choices, pairing, device output rates, stop and forget controls. Use the CLI for manual interface overrides.

| Check | Evidence |
|---|---|
| [Installed app](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122813572/job/164501686212) | The GTK window opened under Xvfb on Ubuntu 24.04. A synthetic phone decoded the QR, checked the TLS fingerprint, entered the separate code and sent video plus audio. The window reported 29.9 camera writes/s and 48.8 microphone blocks/s in a short sample. The test checked preview, meter, device availability, code rotation, microphone cleanup, window exit and absence of an HTTP dashboard listener on port 8765. |
| Setup and removal | The UI test exercised cancellation, a simulated polkit refusal, retry and the login toggle. Removing the DEB disabled the optional boot unit and preserved the currently loaded driver. [Screenshots](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122813572#artifacts) show offline and live states with a synthetic color field. |
| [Driver helper](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122199956/job/164499795248) | Installed missing audio utilities, loaded an available module, enabled and disabled the boot unit, ran the unit after a simulated next boot, and left a previously loaded unrelated camera unchanged. An actual desktop approval prompt, Secure Boot signing and a real reboot still need hardware tests. |
| [Missing module](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122199956/job/164499794890) | The runner can ship a kernel module. The test forced only the initial module lookup to report absence, then used APT and DKMS to install v4l2loopback 0.12.7 for the running kernel and verified a PocketBridge camera. |
| [Linux credential protection](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122813572/job/164501686212) | Real temporary GNOME keyring migration, readback, replacement and deletion passed. Tests also simulated lock and failed readback, preserving the prior credential. |
| [Receiver and reconnect](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122931922) | Linux, macOS and Windows receiver jobs passed. Ten simulated reconnects used changed addresses, pins and one-use challenges. Earlier proofs were rejected. The receiver tests use simulated sessions and the Android test uses a separate emulator. |
| [Android app and desktop package](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122931919/job/164502058648) | Android 14 passed Keystore migration, replacement, forgetting and unreadable-state recovery. The first simulated tether session sent 17 frames and 352 microphone blocks together. After an IP change the app reconnected to standby and later delivered 20 frames with the microphone off. Both sessions completed an HTTPS request and left the host route unchanged. These counts demonstrate integration only. They do not establish a physical phone frame rate. |

### Browser capture from the desktop DEB

The automated benchmark uses the same receiver executable as GTK and starts the CLI diagnostics interface to drive its synthetic network. A separate Chrome origin opens both real Linux devices with getUserMedia. Each server has its own disposable VM. The sender supplies numbered JPEGs and alternating tones while concurrent requests traverse the simulated phone gateway. See the procedure below.

| Audio server | 720p distinct fps | p95 gap | Audio probes | Device skips | Requests |
|---|---:|---:|---:|---:|---:|
| [PulseAudio](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122931919/job/164503961448) | 30.03 | 36.7 ms | 200/200 | 0 video, 0 audio | 154 |
| [PipeWire-Pulse](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53122931919/job/164503961439) | 30.00 | 36.7 ms | 200/200 | 0 video, 0 audio | 201 |

The APK and DEB are temporary test artifacts. GitHub requires sign-in and the test archive expires on 15 January 2027. The archive SHA-256 is `c8318734ac89fd5c6afd7fdd6105a804cb2f4ccf6079d153230085ab8dacaaf7`. Verify both files with SHA256SUMS after extraction. **A physical Android phone, actual USB tethering with mobile data, sustained capture speed, lip sync, desktop permission prompts and 30-minute thermal tests remain open.**

### Browser peripheral updates after the desktop build

The [browser regression suite](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53123327635/job/164503299217) verified the new browser controls against generated media and simulated input backends. Coverage includes two-finger scroll, pointer speed, gesture cancellation, controller dead zone and return to center, and volume adjustment without unmuting. These changes are in browser source after the test package revision. They do not add a phone speaker device or tablet driver to the Linux desktop yet.


## Earlier Linux call preview · v0.2 and v0.3 benchmarks

[Setup, hardware test and rollback](LINUX_AV.md) · [Development plan](ROADMAP.md) · [Runtime revision](https://github.com/hassanraza-ai/pocket_bridge/commit/a1f932375fb63c65a37516b742b18b4dc34a5407f8f6915b010ddd9e3c41a5b0)

The native Android sender now defaults to 1280 × 720, requests 30 fps and uses camera timestamps to pace both HD and 480p. It reuses image buffers, reduces JPEG quality under pressure and reserves queue capacity for microphone blocks. The receiver exposes `--tether --system-devices` and reports device writes, skips and failures separately from preview traffic. Linux device setup is still required.

### Browser benchmark with a simulated phone

[Source workflow](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53119681050) · [Packaged workflow](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53119681025)

Each Ubuntu VM creates a dedicated v4l2loopback node with exclusive capture and uses a real desktop audio server. A synthetic sender transmits pre-encoded 1280 × 720 JPEGs with a changing six-bit frame number, plus 48 kHz mono PCM alternating between 500 Hz and 1000 Hz. Chrome opens both OS devices through getUserMedia on a separate loopback page. It counts changed frame IDs over 20 seconds after warm-up. Small deviations above 30 can occur at the sample boundaries. No fake browser media devices are used.

| Receiver and server | Distinct fps | p95 / max gap (ms) | Tone probes | Changes | Upstream requests |
|---|---:|---:|---:|---:|---:|
| [Source, PulseAudio](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53119681050/job/164491892262) | 30.00 | 38.3 / 41.1 | 200/200 | 20 | 160 |
| [Source, PipeWire-Pulse](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53119681050/job/164491892494) | 30.02 | 36.2 / 39.1 | 200/200 | 19 | 194 |
| [DEB, PulseAudio](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53119681025/job/164493884048) | 30.04 | 37.1 / 40.9 | 200/200 | 19 | 154 |
| [DEB, PipeWire-Pulse](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53119681025/job/164493884046) | 29.99 | 36.0 / 37.4 | 200/200 | 20 | 214 |

The isolated PC has one default route through a simulated phone to an upstream HTTP service. The requests count successful responses while media is active. The tests verify the route remains unchanged and check removal of the temporary microphone on normal disconnect. All source measurements above reported zero skipped video frames and audio blocks. Both DEB jobs verified the Android-tested archive's checksums and ran the extracted executable. Each reported zero device skips through warm-up and during the sample.

The [initial PulseAudio test](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53118887353/job/164489395463) showed 64 skipped audio blocks even though the tone was audible. We shortened playback buffers, requested the low-latency no-rewind null sink when available and added a fallback for older servers. We now report skips through warm-up and during the measurement separately. The probe samples are periodic and cannot rule out every short dropout.

### Android integration and remaining work

The [Android 14 emulator and installed Linux DEB](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53119681025/job/164491892209) exercised the actual QR payload, scanner result handling, code and feature prompts, rejection of a wrong code, camera and microphone transmission, disconnect and an IP change. The first tether session received 10 HD frames and 356 microphone blocks. The resumed session waited in standby before user action and received 16 HD frames with the microphone off. HTTPS succeeded during both streams and the host default route stayed the same. The test uses an emulator relay for NAT. ADB manages the emulator, and the receiver's executable search path is empty during the tether test.

The matching test archive from that job contains the debug APK, Linux DEB and SHA256SUMS. Its ZIP SHA-256 is `859326c91a84fffbdd0f41ac4ec42baa011cb7f1de6d0196a6aaaf790151d01d`. The archive expires on 15 January 2027. See the [workflow artifacts](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53119681025#artifacts).

[The receiver suite](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53119681067) passed on Linux, Windows and macOS. It includes Linux device detection, host library selection, Pulse fallback, 30 fps camera configuration and reopening an output after its worker fails. [The routing regression test](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53119681008) passed independently. The [local call check](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53120203470) reopened the live devices in a fresh Chrome process after the main source benchmark. With generated media over five seconds, it measured 30.01 fps on PulseAudio and 30.00 fps on PipeWire-Pulse. All 50 audio probes exceeded −50 dBFS on each server. The [local instructions](LINUX_AV.md#optional-website-check-on-the-pc) use a 20-second window.

**Open gates** — The Linux throughput test supplies frames at 30 fps and bypasses phone encoding. The emulator tests the Android app and session behavior. Neither establishes a physical phone's sustained capture rate, speech quality, end-to-end latency, A/V sync, battery use, reconnect behavior with a physical cable, or simultaneous carrier internet access. Confirm these with a 30-minute hardware call before promoting the preview. See the newer desktop results above. Hardware encoding remains a separate hardware experiment.


## Earlier automatic USB tethering on Linux and Android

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
| Camera | Front and rear, 640 × 480, optional 720p | CameraX, 720p by default or 480p, target 30 fps | AVFoundation, 640 × 480 |
| Audio | AudioWorklet | AudioRecord | AVFoundation |
| Motion | DeviceMotion where supported | SensorManager | Core Motion |
| Location and battery | Browser and OS dependent | Separate opt-ins | Use browser where supported |
| Ambient light and proximity | — | When reported by the phone and supported by the receiver | — |
| Touchpad | Per-session PC approval | Per-session PC approval | Use browser |
| Keyboard | — | Per-session native Linux approval | — |
| Gamepad and PC audio | Separate opt-ins | Per-session Linux desktop permission | Use browser where supported |
| Drawing tablet | — | Linux desktop approval | — |
| Files and mirrored screen | Separate opt-ins | Use browser | Use browser where supported |

All phone clients require foreground operation. Every optional output depends on the receiving OS and its installed drivers. Use the [setup guide](README.md) and [hardware checklist](HARDWARE.md).

## Alpha package evidence

[Build run 53086932403](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53086932403) passed with source revision `4f4d17c570e30777484f1995e28691bf635f6aedf9a8e3e03446871023797f5f`. The Windows portable and installed binaries, installed Debian package and extracted AppImage served their HTTPS phone UI, dashboard and pairing QR on loopback. The AppImage runtime also launched with extraction mode. The jobs exercised Windows and Debian removal. The Android release APK passed v2 and v3 signature verification and package checks. The [receiver suite](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53086689544) passed on Linux, Windows and macOS with simulated browser and Linux virtual device checks. No testing on user hardware is implied.

The signing certificate SHA-256 fingerprint for this alpha APK is `dabd95644f216a3b741420b7cc0be81a2945ee39c70a097d7ad6cb72983fbbb2`. The key was disposable. A new build will have a different signing identity. Do not substitute a later artifact for this one.

## Earlier receiver and dashboard evidence

The [receiver revision](https://github.com/hassanraza-ai/pocket_bridge/commit/2d14263b7b99e7c36c54e2285300c988f605a5c6eb2a7a00e94cef57ad64a180) includes the desktop, browser and optional Linux camera selection changes.

- [Ubuntu](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844428) and [Windows](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844342) passed 48 receiver tests each, including the temporary-certificate TLS handshake. The local read-only run passed 47 tests without that filesystem-dependent case.
- [Browser integration](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844247) passed using Chromium and WebKit on Linux. Chromium exercised HD, simulated motion and location, transfer of a generated file, controller approval, screen and audio sharing, and disconnect cleanup. WebKit exercised generated camera capture and denial. The [separate X11 check](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53076527843) exercised pointer events in an isolated virtual display.
- [Linux virtual devices](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844476) returned a generated 500 Hz tone through PulseAudio. FFmpeg read 640 × 480 and then 1280 × 720 from the same nonexclusive node across two sessions. A separate exclusive node passed a single 1280 × 720 session. [PipeWire](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844410) also passed audio readback and cleanup.
- [Android JVM tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53077505190/job/164359242794) passed with the HD changes. [iPhone SDK type checking and wire tests](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53074715918) passed on the Swift sources. No native app was installed.
- The [macOS receiver check](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53078013131/job/164360844396) passed. Desktop packaging in this alpha covers Linux and Windows only.

Linux camera caveat — The [initial reconnect test](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53077505023/job/164359242307) could not reopen an exclusive capture node. [The permissions check](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53077703344/job/164359889970) showed the runner retained write access. See [the upstream issue](https://github.com/letmaik/pyvirtualcam/issues/61). Choose a nonexclusive node for repeated sessions when supported. The receiver never changes kernel module settings.

## Original milestone decisions and open gates

| Stage | Delivered in source | Remaining evidence or decision |
|---|---|---|
| M0–M1 | Platform matrix, [trust review](SECURITY.md), IP selection, TLS, pairing, session cleanup | Physical USB reachability and continued mobile data |
| M2–M4 | JPEG, PCM, motion, dashboard, optional drivers, local motion feed | Two real video consumers, permission behavior, sensor calibration and 30-minute audio sync |
| M5 | OS checks, diagnostics, [upgrade and rollback guide](OPERATIONS.md) | Alpha packaging approved. Validate clean installation and removal on physical systems. |
| M6 | Adaptive and HD profiles, bounded device queues, [timing and codec probes](PERFORMANCE.md) | Actual end-to-end latency, power, heat and clock drift. There is no drift correction. |
| M7 | Android and iOS client source with per-process identity and explicit pairing | Device acceptance pending. Android tether mode now supports one trusted peer. Platform keystore migration is planned. |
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

## Earlier optional HD

At this revision, browser and Android senders could select 1280 × 720 while retaining 640 × 480 by default. The receiver rejects mid-session format switches. Forty-seven in-memory tests passed on Linux. [The 30 fps synthetic load check](PERFORMANCE.md#optional-720p-stress-test) delivered all generated packets on loopback. No hardware frame rate is implied.
