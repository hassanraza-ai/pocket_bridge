# Phone and desktop acceptance test

Run once per device pair and connection mode. Start with the matched [Android and Linux development pair](DESKTOP.md) over USB tethering, then test browser compatibility separately. Use only your own devices and keep unrelated people and conversations out of the test. Never post private keys, pairing codes, or raw recordings.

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

### Optional features and client differences

- Repeat pairing from the Android or iPhone client with the temporary receiver identity. Restart the receiver and check the previous scan fails. Scan the new QR, verify a fresh code is needed, then test locking, app switching and permission denial. Confirm no capture resumes without a new gesture.
- Compare the default camera profile and HD in the browser and on Android. Reconnect between resolutions. On Linux record the selected device and exclusive capture setting. Use `python linux_devices.py camera --camera-device /dev/video42` and then `python linux_devices.py hd --camera-device /dev/video42` with your actual idle test node. Check whether a second session can reopen it. Verify output dimensions and actual delivered FPS in a consumer. Report upscaling or letterboxing. Follow [the timing procedure](PERFORMANCE.md#congestion-and-field-checks).
- On Windows, check the installed virtual camera and cable in Teams and OBS. Record driver names and versions. Confirm the intended cable receives audio without local playback. On macOS, check the selected camera in FaceTime and verify audio routing independently.
- On Linux, test the touchpad separately on X11 and Wayland when supported. Use a blank test window. Confirm that denial, revocation and closing the approving dashboard each prevent further clicks.
- Check approximate and precise location separately without recording coordinates. Confirm dashboard readings clear after stopping. Mark unsupported battery APIs as unavailable.
- Transfer a disposable file in both directions. Decline first, then accept. Save and compare byte counts and contents. Confirm unsaved data vanishes on disconnect.
- Share only an innocuous test tab. Test muted reception, unmuting, audio-only playback and stopping from each side. Stop the browser's capture directly and check the phone disconnects.

### Native desktop and sensor checks

- Start from the matching test manifest. Record the source revision and package hashes. In the GTK app cancel setup, decline administrator approval, then approve if you want to install the listed dependencies. Confirm the app stays usable after each step. Verify camera and microphone independently.
- On the USB cable, keep mobile internet active and verify a real site sees both devices at once. Record 30 minutes, ten replug cycles, suspend, a real desktop lock and the steps required to resume. Record any stale picture or retained microphone. Stop immediately if an input remains active unexpectedly.
- Test pen pressure, release mid-drag and gamepad neutral state after an interrupted link. Route a harmless audio test to the phone only and check mute, volume, audio focus and removal.
- Start motion with the microphone. Stop motion and check that microphone audio continues. Test missing light and proximity sensors, stationary and rotated readings, coarse location and provider revocation. Keep real readings and addresses out of shared logs.
- If strong biometrics are already configured and you choose to test the local save prompt, check cancellation, timeout and acceptance. Do not enroll a fingerprint or alter sign-in settings for these checks.

### Native development pair

Use harmless fixtures and note failures by mode. Record the package revision and use only devices you own or have permission to test. Each line below starts unverified.

1. Scan the QR optically and confirm the same six digits. Try declining and letting the invitation expire. Pair again, then unplug. If remembering is enabled, reconnect and verify no sensor activates until requested.
2. In a call, confirm the website uses PocketBridge for both inputs. Check the live desktop diagnostics, **Test my call** and Android desk view. Speak and pause. Check lip sync, desktop frame rate, perceived motion, battery change, heat and mobile data over 30 minutes. Report rates separately for preview, Linux output and the browser.
3. In Phone radios, decline a scan, then approve a scan and read a known BLE battery accessory. Test an unsupported device and revocation. In Speaker, start with quiet non-sensitive playback and disconnect a Bluetooth headset. Check unintended rerouting. On Android 16+ compare hotspot reports with Settings while USB internet is active. Only test a hotspot you are allowed to use. Stop before making manual changes.
4. Use a printed page to check the rear camera, center focus, torch, crop, rotation, freeze and resume while speaking. Verify browser playback remains live and no page persists after stopping.
5. On a supported Sway desktop, check output positions before and after. Move a small test window to the new monitor. Check all three sizes, rotate the phone view, unplug and verify the original layout. Keep private content off the extra display.
6. Select disposable local files in each direction. Decline, pause, cancel, verify hashes after saving and try a duplicate name. Check the real Android picker. Preview selected text before copying and confirm no unsolicited clipboard changes.
7. Run a local slide show and a media player separately. Test the four approved actions in each. Stop and confirm input ends. Check non-US keyboard layouts and custom shortcut mappings separately.
8. On a private network only, choose **Trusted Wi-Fi…**, confirm the adapter, approve a fresh QR and disconnect. Verify that no saved Wi-Fi trust remains. Test address changes and access point isolation. Verify the USB route independently before and after.

### Blank result sheet

Copy the table once per device pair. Record the commit, OS versions, client, driver versions, connection type and selected options above it.

| Check | Result | Measurement or redacted symptom | Recovery |
|---|---|---|---|
| Tethered internet before, during and after | Untested | | |
| Pair, deny, rescan and reconnect | Untested | | |
| Default and HD video in two consumers | Untested | | |
| Audio routing and 30-minute sync | Untested | | |
| Motion and optional readings | Untested | | |
| Disconnect, lock and background | Untested | | |
| Setup decline, recovery, upgrade and removal | Untested | | |
| Optional pairing confirmation and revocation | Untested | | |
| Touchpad, pen and gamepad | Untested | | |
| File offer, accept and decline | Untested | | |
| PC screen and audio | Untested | | |
| Battery, heat, latency, FPS and drops | Untested | | |
