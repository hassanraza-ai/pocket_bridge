# Extended display on Sway

Use the matched Linux and Android development pair over USB tethering. This creates a second workspace on the existing Sway desktop. The original browser mirror remains a separate option. GNOME, KDE, ordinary X11 sessions and Windows are outside this backend.

1. Start PocketBridge inside your Sway session. It looks for Sway 1.8 or newer, `/usr/bin/swaymsg` and `/usr/bin/grim`. No driver or elevated access is used. Close anything sensitive before testing.
2. On Android select **Extended display · Sway**, pair, and tap **Start sharing**. The mode is view-only. No microphone, camera, mouse, key or file access is enabled.
3. On Linux, choose Landscape (1280 × 720), Compact (960 × 540) or Portrait (720 × 1280), and click **Create and share display** within 45 seconds. Stop sharing to decline.
4. A new headless monitor appears to the right. Use your Sway key bindings to move a window to that monitor. The phone sees everything shown on that output, including notifications. **Rotate view** rotates the phone image locally. Stop and reconnect to change the desktop resolution.
5. Use **Stop display** on the phone or **Stop sharing** on Linux. Verify in `swaymsg -t get_outputs` that the extra display disappeared. If a crash leaves an output, verify its exact name before removing it in Sway. Never remove another application's virtual display.

## Limits and recovery

The receiver checks the monitor identity and layout before and after reading the named output. It refuses to share when Sway moves the existing displays or places the new one somewhere unexpected. Screen capture permission, compositor settings and screen-lock notifications vary. A capture failure or an unexpected resize ends the stream. Stop sharing before leaving the computer.

This is a reading and reference display. A JPEG frame is limited to 512 KiB, with up to 12 per second and one frame awaiting acknowledgment. It has a separate performance target from the phone camera. No screen recording is saved. If the image is too complex, use Compact.

[Virtual test](https://github.com/hassanraza-ai/pocket_bridge/actions/runs/53152311560) · [Sway virtual output support](https://github.com/swaywm/sway/issues/7019) · [Sway output configuration](https://man.archlinux.org/man/sway-output.5.en)
