# PocketBridge technology recommendation

## What to build next

I recommend **Flutter for the product UI, Rust for the connection core, and platform code for devices**. Start with the Linux desktop as a pilot and keep shipping the working Kotlin and GTK apps during the transition. The [Studio preview](STUDIO.md) starts this migration with the Android tool picker, the Linux activity dashboard and Rust device selection and stream status. Kotlin, Python and GTK still own sharing, transport and consent.

A single experience matters most where people switch devices. A phone and PC should agree on who is connected, what is live, what needs consent, and how to stop. Keep these as separate states. A paired phone can have zero active devices. Only the same connection may reuse a previously approved input mode.

| Layer | Choice | Responsibility |
| --- | --- | --- |
| Phone and desktop interface | [Flutter and Dart](https://docs.flutter.dev/reference/supported-platforms) | Share pairing, permission status, presets, device list, diagnostics and accessibility. Adapt navigation, focus, gestures, text size and spacing for each form factor. |
| Session core | Rust with Tokio and a small versioned [native interface](https://docs.flutter.dev/interop/bind-native-code) | Own the state machine, local discovery, pinned transport, queue budgets, timeouts and metrics. Keep secrets in the OS key store. Give the UI events and commands only. |
| Android | Kotlin, [CameraX](https://developer.android.com/media/camera/camerax), AudioRecord and platform sensors | Keep native capture and permissions. Render preview through a texture. Leave raw frames and audio off the Dart UI thread. |
| iPhone | Swift and [AVFoundation](https://developer.apple.com/av-foundation/) | Native camera and microphone authorization, capture, interruption handling and routing. Verify on a physical iPhone. |
| Linux | [V4L2](https://docs.kernel.org/userspace-api/media/v4l/dev-capture.html) with v4l2loopback, [PipeWire](https://docs.pipewire.org/page_module_loopback.html) or PulseAudio, [RemoteDesktop portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html) and X11 | Expose camera and mic to real applications. Keep control consent separate. Keep administrator work isolated in the existing setup helper. |
| Windows | C++ or Rust bindings for [Media Foundation virtual cameras](https://learn.microsoft.com/en-us/windows/win32/api/mfvirtualcamera/nf-mfvirtualcamera-mfcreatevirtualcamera), separate audio driver project using [SysVAD](https://learn.microsoft.com/en-us/samples/microsoft/windows-driver-samples/sysvad-virtual-audio-device-driver-sample/) as a reference | Detect supported OS builds before offering camera setup. Test signed driver installation, removal and upgrades separately from app updates. |
| macOS | Swift with a [Core Media I/O camera extension](https://developer.apple.com/documentation/coremediaio/creating-a-camera-extension-with-core-media-i-o) and [Core Audio plug-in](https://developer.apple.com/documentation/coreaudio/creating-an-audio-server-driver-plug-in) | Package and sign the native components, show OS approval state and test selection in a browser and a meeting app. |

### Why this combination

Flutter gives this small project a single UI toolkit across the five targets. It brings a runtime, plugin maintenance and desktop accessibility work. Prototype the smallest and slowest target first. If the desktop pilot fails keyboard navigation, screen reader or memory goals, retain GTK on Linux. If Android becomes the only priority, [Jetpack Compose](https://developer.android.com/jetpack/compose) is the smaller change for its existing Kotlin app.

Rust is worth introducing for a shared protocol, bounded buffers and predictable cleanup. The cost is another build toolchain and a new language boundary. Keep Python as the reference receiver, diagnostics tool and integration-test harness until both implementations pass the same scenarios. Avoid moving working drivers or rewriting the Android capture pipeline to change the look of the UI.

## Delivery sequence

1. **Stabilize tool switching.** A single local connection survives Stop sharing. Stop all input before acknowledging idle and clear saved grants on disconnect. Test delayed approvals, lost responses, unplugging, phone or PC locking and expired sessions.
2. **Prototype the desktop UI.** Start with one Linux window connected to the current private receiver channel. Show connected phone, connection type and active devices at the top. Give each pending device a clear Allow and Decline action. Show a microphone meter in mic-only mode and preview plus actual output fps for a call. Include a visible Disconnect button.
3. **Extract the core incrementally.** Build a Rust library behind a versioned interface and replay synthetic protocol traces against it. Migrate session state before media. Keep an immediate fallback to the existing receiver until disconnect and consent behavior match.
4. **Measure media before changing codecs.** Compare the existing JPEG and PCM path with a prototype using hardware video encoding and [WebRTC](https://webrtc.org/) with Opus. Keep discovery and connections local. Measure end-to-end capture latency, input delay, audio gaps, actual website fps, battery use, heat and dropped frames while tethering carries an internet download. Do not send raw frame buffers over the UI bridge.
5. **Port only after proving the pilot.** Reuse the session UI on Android with Kotlin capture, then add the Windows and Apple adapters. Track camera, microphone, pointer, keyboard and gamepad separately by platform. Hide unsupported combinations and explain missing permissions beside the feature.

## Acceptance criteria for a release candidate

- One scan permits multiple tool changes on the same connection. Stopping and disconnecting have distinct labels. A new session never inherits input grants.
- A 20-minute hardware run targets 720p at 30 fps as measured by the receiving call app, with simultaneous mic audio and tethered browsing. Report average and low-percentile fps, audio gaps, dropped frames and device temperature. The GTK preview refresh rate is a separate metric.
- Compare median and 95th-percentile touch-to-pointer delay under load. No stuck drag, held gamepad button, duplicate submitted text or capture after stopping.
- Check large text, screen readers, keyboard-only use and narrow screens. Reproduce clean installs and upgrades. Publish supported devices only after checking native app selection, permission denial and removal on the target OS.
