# Phone speaker and input on Linux

These controls require a matching development APK and desktop DEB. [Set up USB tethering and pair](DESKTOP.md) as usual. Leave mobile data on. Each session needs a fresh choice on Android and approval in the Linux window, even for remembered phones. Keep both screens in view. To refuse or revoke, press **Stop sharing** on the PC. Close the phone app to disconnect.

## Send one app's audio to the phone

1. On Android select **Use phone as speaker**. It clears capture choices, including the microphone, to avoid feedback. Tap **Start sharing**.
2. On Linux choose **Allow phone speaker**. The app creates a temporary playback device in your PulseAudio or PipeWire-Pulse session. It stops setup if the audio server reports that the new output has become the default.
3. Start playback in the desired PC application. In its output settings or the Playback tab of your volume mixer, route only that application to **PocketBridge Phone**. Check what is routed before listening. Any stream sent there, including notifications, can reach the phone.
4. Tap **Enable sound** and adjust volume. Playback begins muted. Muting silences the phone while audio still travels to it. Stop sharing to remove the output and end transmission.

The receiver reads a private FIFO from the [pipe sink](https://docs.pipewire.org/page_pulse_module_pipe_sink.html). It queues up to four 20 ms blocks and skips queued audio older than 100 ms. This limit excludes transport and hardware buffers. Android uses [AudioTrack](https://developer.android.com/reference/android/media/AudioTrack). If setup fails, verify a working default output and support for module-pipe-sink. Browser screen sharing has its own permission and is never started here.

## Control the desktop

On Android select one option below and tap **Start sharing**. On Linux confirm the matching request only when you intend to give that phone control over the entire session. Never approve an unexpected request. Stop before opening administrative dialogs. A virtual controller can affect background applications.

| Mode | What to try |
|---|---|
| Touchpad | Move a finger to point, scroll with two fingers and tune pointer speed. The desktop uses the X11 backend on X11 and uinput under Wayland. |
| Gamepad | Drag from center to steer. Adjust the dead zone to suppress small movements. A, B, X, Y and the shoulder and trigger buttons are digital. |
| Drawing tablet | Draw in the active rectangle. Coordinates span the virtual tablet. A stylus can supply pressure. Finger contact is full pressure. Configure monitor mapping in the desktop tablet settings where supported. |

Gamepad and tablet each need a dedicated session and existing write access to /dev/uinput. This grants powerful input privileges. The camera setup helper does not grant these rights. Keep the receiver unprivileged. Do not give everyone access to the device. If permission is unavailable the request remains disabled. Stop and reconnect after an administrator configures access.

A lost controller or pen report stream triggers release after 500 ms. Reconnection does not restore control. Test the first session in an empty drawing or gamepad tester. Physical pen accuracy, monitor mapping, game recognition, desktop policies and phone speaker latency remain unverified.

## Wire format

The phone requests speaker, tablet, game or touch by name with a request message. The desktop approves a fresh request over its private channel. The receiver replies with the matching on or off message. See the [packet table](README.md#protocol-and-limits). Type 8 travels to Android only. Type 9 uses a contact byte followed by three unsigned big-endian 16-bit values. X and Y range from 0 to 32767 and pressure from 0 to 1023. Pressure must be zero after release. Gamepad and pen send periodic full state while active.
