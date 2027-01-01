# What PocketBridge should do next

The first minute matters most. Connect the cable, keep mobile data working and choose the task on your phone. Both screens should tell you what is connected, what is live, and who needs to act. A phone sitting in a stand for a call is hard to reach. The computer needs a stop control of its own.

See [the nine-phase plan](PLAN.md) and [test evidence](PROGRESS.md) for the current implementation. These priorities guide physical testing and future revisions. The native preview is ahead of the public alpha.

## Three things to get right first

1. **Pair once without typing a long code.** The Linux and Android development pair uses a short-lived single-use invitation. Compare both screens and approve on Linux. Only manual recovery and the older alpha need a separate code. Keep the credential out of URLs and logs. Do not silently authorize the first scanner. If two phones try, time out, withdraw the invitation and make the conflict clear. Keep manual pairing as a recovery path. A returning phone should connect idle with no capture, typing or movement.
2. **Show what the other app actually receives.** Use the local **Test my call** action in the Linux window. Ask the browser for only the named PocketBridge camera and microphone. Count changing frames and live audio, then release both devices. No recording or upload. Separate phone capture, cable transfer, driver output and browser permission failures. Each failure should offer one relevant action. Never replace a missing phone camera with a laptop camera without asking.
3. **Make controls usable from across a room.** Let the user maximize the pad, swap left and right controls, or keep a compact row of editing keys above the phone keyboard. Validate the dedicated slide and media controls in real applications. Start with X11 and Wayland testing, keyboard layouts and non-English input. Measure control lag and keep file transfers in their own sessions. A held button must release on interruption and a missed acknowledgement must never trigger an automatic resend.

## Then add features that save a second device

| Priority | Decision | Acceptance check |
|---|---|---|
| 4 | Test **Document camera** with rear camera, center focus, rotation, crop and freeze. A teacher should be able to show a page during an existing call. | Switch from face to page without losing the browser's selected camera or interrupting audio. Mark a frozen frame prominently and clear it on disconnect. |
| 5 | Test **Files and text** for a selected file, photo or text snippet. Show the recipient and size, require acceptance and offer a cancel action. | Resume only within the existing session. After disconnect, select and approve the item again. Never mirror clipboard history or auto-open received files. |
| 6 | Test **Desk view** with optional clock, battery, connection status and call controls. Let the display dim when the OS permits. | Run a real 30-minute tethered call, log only aggregate performance with consent, and compare heat, battery and latency at 720p and 480p. |
| 7 | Give Windows the same setup, device preview and stop controls after testing approved drivers on Windows 11. | Repeat the Linux browser, recovery, upgrade and removal tests on a real Windows client. |

## Simplify the default experience

- Keep **Call**, **Mouse & keyboard** and **Speaker** visible. Save each user's preferred camera and pointer speed. Never save permission to capture or inject input. Keep a clear way to select individual devices.
- Group gamepad, tablet, motion, proximity and GPS under **More devices**. Show what each one works with, such as a browser, an app, or the local API. Hide unavailable choices and explain them in diagnostics.
- Put direct ADB, private IP entry and driver details in troubleshooting. Keep tethering as the normal Android route. Avoid network changes and automatic fallbacks.
- Keep fingerprint recognition inside the phone. Use the site's own passkey flow for sign-in. Drop raw fingerprint emulation, unattended keyboard access, automatic clipboard syncing and public internet control from the roadmap.
- Keep 4K and 60 fps deferred until basic calls are dependable on real hardware. Limit the experimental [additional monitor](DISPLAY.md) to supported Sway sessions. Keep the browser mirror separate.

The shipped status of each feature belongs in [test evidence](PROGRESS.md). These priorities are proposals. The [roadmap](ROADMAP.md) and [hardware checklist](HARDWARE.md) track the tests needed before release.
