# Phone speaker and input on Linux

These controls require a matching development APK and desktop DEB. [Set up USB tethering and pair](DESKTOP.md) as usual. Leave mobile data on. Approve each input mode once per connection. A new connection needs new approval, even for remembered phones. Keep both screens in view. Choose **Decline control** when available, or **Stop and disconnect** on the PC. Use **Disconnect** on Android to end the session.

## Mouse and keyboard

In the matching Android and Linux development builds, choose **Mouse & keyboard** and tap **Start sharing**. This preset clears camera, microphone and other sensor choices. You can also choose **Keyboard** or **Touchpad** independently. To use the phone as a remote during a call, select the relevant switches together before you start. Linux asks for exactly the requested control. Choose **Allow mouse and keyboard** on the PC only if you trust the phone.

1. Focus a blank text editor. Move a finger to point. Tap to click, tap with two fingers to right-click, and slide two fingers to scroll. Hold still until the pad says **Dragging**, move your finger and lift to release. Dedicated click and scroll buttons and pointer speed remain available.
2. Tap **Type on your PC** and compose a line on the phone. **Send** types up to 96 printable ASCII characters into the focused PC application. **Enter** is separate. If the connection drops before confirmation, check the PC before sending again. The app does not retry text.
3. Use arrows, Backspace, Delete, Tab, Escape, Home, End and page keys. The editing shortcuts send Ctrl+A, C, X, V, Z and F. Copy and paste use the PC clipboard. PocketBridge does not read it. Close the phone keyboard to get back to the full touch area.
4. Tap **Stop sharing** on Android to pause control and [choose a different tool](DESKTOP.md#switch-tools-without-scanning-again). Choose **Disconnect** to end the pairing session. Reconnecting never restores input permission. A drag needs renewal every 120 ms and the receiver releases after 500 ms without renewal.

Prefer X11 for the first trial. It uses XTEST and the PC's base and Shift layout levels. Release modifier keys and turn off Caps Lock. On Wayland, an accessible /dev/uinput uses a virtual US keyboard. Use the matching layout. When that device is unavailable, the 0.5.2 test receiver requests the selected devices through the [Remote Desktop portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html). Confirm the system dialog if shown. This fallback depends on your desktop and does not cover gamepad or drawing tablet. Unicode text, secure login prompts, native Windows typing and browser keyboard control are outside this preview. Use a trusted phone keyboard and avoid typing secrets. The phone keyboard app may have its own suggestions or retention policy.

### If the phone still asks for approval

Pairing confirms the phone. **Allow mouse and keyboard** grants control for that tool. The phone rechecks the request without repeating keystrokes. An unanswered request expires after 45 seconds, or 90 seconds when controller setup needs administrator approval. Check the Linux window for a system prompt, a declined request or an unavailable device. If Linux cannot provide the requested input, the matching phone can continue an accompanying mic stream. Stop sharing to retry. Use the matching test versions on both devices.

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

Gamepad and drawing tablet run separately. Select the tool on Android, tap **Start sharing** and choose **Allow drawing tablet** or **Allow gamepad** on Linux. If direct access to /dev/uinput is unavailable, the DEB asks for authorization through [polkit](https://www.freedesktop.org/software/polkit/docs/latest/pkexec.1.html). The helper creates one specific [virtual input device](https://docs.kernel.org/input/uinput.html) and drops administrator privileges before reading reports. It keeps the device neutral between uses on this connection. No device permissions or group memberships are changed. If the prompt fails, check for an installed desktop authentication agent and uinput kernel support. Do not run the receiver as root or make /dev/uinput world-writable.

A lost controller or pen report stream triggers release after 500 ms. Reconnection does not restore control. Test the first session in an empty drawing or gamepad tester. Physical pen accuracy, monitor mapping, game recognition, desktop policies and phone speaker latency remain unverified.

## Wire format

The phone requests speaker, tablet, game, touch, keys or remote by name. The native receiver advertises the keyboard and drag extension with the WebSocket response header `X-PocketBridge-Input: 1`. The `keys` grant permits typing alone. The `remote` grant permits both mouse and keyboard. A pointer-only grant cannot be upgraded in place. The desktop approves a fresh request over its private channel. The receiver replies with the matching on or off message. See the [packet table](README.md#protocol-and-limits). Type 8 travels to Android only. Type 9 uses a contact byte followed by three unsigned big-endian 16-bit values. X and Y range from 0 to 32767 and pressure from 0 to 1023. Pressure must be zero after release. Gamepad and pen send periodic full state while active.

Type 4 actions 4, 5 and 6 start, release and renew a drag, with both deltas zero. Type 11 carries a one-byte operation. Zero takes one printable ASCII line without a newline. Operations 1–13 are Enter, Backspace, Tab, Escape, left, right, up, down, Delete, Home, End, Page Up and Page Down. Operations 32–37 are Ctrl+A, C, V, X, Z and F. Each action includes key release. The receiver replies `keys:sent` after injection. This confirms delivery to the OS only. No text is echoed. Typing is limited to 160 strokes per second.
