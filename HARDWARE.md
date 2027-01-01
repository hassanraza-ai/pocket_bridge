# Phone and desktop acceptance test

Run once per device pair and connection mode. Start with Android Chrome and Linux over USB. Use only your own devices and keep unrelated people and conversations out of the test. Never post private keys, pairing codes, or raw recordings.

## Setup

- Record the commit, phone model and OS, browser version, desktop OS and audio/camera drivers. Record USB tether, hotspot or LAN separately.
- Confirm the USB cable supports data. Enable tethering, identify the PC address, and open the [setup instructions](README.md). Verify a website loads before starting PocketBridge. Keep the same network throughout.
- On Linux, `ip route get 1.1.1.1` shows the interface the kernel would use. Check the selected device matches the tether interface. Record only the interface name. If another route is selected the test does not demonstrate tethered internet.
- Run the Linux device checks separately, then start the receiver with `--mic --camera`. Use headphones and keep speakers muted to prevent feedback.

## Checks

| Check | Pass condition |
|---|---|
| Pairing | Phone opens the displayed HTTPS URL without warnings. Wrong code fails, current code works. |
| Consent | Motion only leaves camera and microphone off. Denied capture stops cleanly. |
| Motion | Lying flat, one acceleration axis is near ±9.8 m/s². Rotate the phone and check readings change. Record missing axes separately. |
| Camera | Both lenses work in separate sessions. Verify orientation. Confirm the video appears in OBS and a browser call app, one at a time. |
| Microphone | Choose PocketBridge in a call app. Confirm voice is intelligible and silence returns when sharing stops. |
| Concurrent use | Enable all three streams. During a 30-minute session, load new pages on the PC over mobile data and repeat the route check. Note data charges. Check audio sync, heat, freezes and dropped connections. |
| Stop | Try both stop buttons, tab backgrounding and cable removal in separate sessions. Confirm phone capture indicators clear, microphone source is removed, video stops and the old code is rejected. |
| Recovery | Restore tethering, check the PC address, restart if it changed and pair again. No capture should resume without consent. |

## Record

For each row use pass, fail, unavailable or untested. Include the first failing step, exact non-sensitive error and time to recovery. A LAN pass does not establish USB support. A local dashboard preview does not establish OS device support.

### Optional virtual gamepad

On a host with trusted prerequisites, select a receiver backend and use a controller settings panel. Verify no device appears before approval. Test the stick corners, simultaneous buttons and release, then disconnect the network while holding a button. Check neutral state and removal. Reconnect with a new code and verify a fresh approval is required. Repeat with the dashboard closed. Record Linux input events or Windows controller state without other applications accepting input.
