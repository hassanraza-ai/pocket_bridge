# PocketBridge for Linux · Desktop preview

Use an Android camera and microphone in a Linux call while the same USB cable carries internet. The native window supports pairing, preview, system output, reconnect and driver setup. The command-line receiver and browser dashboard remain available separately. **This is a test build.** Use v0.5.2-alpha for the native window.

## Install the matched pair

1. On Ubuntu or Debian with Python 3.10+, GTK 3 and glibc 2.35+, [download the Android APK, matching DEB and checksums](https://hassanraza-ai.github.io/pocket_bridge/#download). Check `uname -m` on Linux. Use x86-64 for `x86_64` or ARM64 for `aarch64`.
2. Stop any old receiver. In the download folder, verify both files show OK before proceeding. The package conflicts with the original `pocketbridge` package. Review APT's proposed changes. For ARM64, replace `x86_64` with `arm64` in the file name below.

   ```sh
   sha256sum -c --ignore-missing SHA256SUMS
   sudo apt install ./PocketBridge-0.5.2-alpha-linux-x86_64.deb
   ```

   To keep an existing installation in place, [extract the DEB and run the CLI](LINUX_AV.md) instead. The administrator helper is available only from the installed package.
3. Install the matching verified **PocketBridge USB Test** APK on Android 8+. The debug app ID ends in `.dev`. A temporary signature can require removing the previous USB Test app, which clears its pairing. Revoke any temporary permission to install APKs when finished.
4. Open **PocketBridge** from your Linux applications menu, or run `pocketbridge-desktop` in a desktop session. Run it as your own account. The app checks the desktop prerequisites even before a phone is attached.

## Set up devices

Choose **Set up devices**. The window explains missing packages and offers **Prepare the camera on future boots**. Leave that off for a temporary load. Choose **Apply setup** to request approval through your desktop's [polkit agent](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html). Cancel the review or authentication prompt to skip setup.

- The helper checks the running kernel and installed module. When needed it asks APT for matching kernel headers, `v4l2loopback-dkms`, `pulseaudio-utils` and their dependencies. It uses configured package repositories and refuses package removal. An existing PulseAudio or PipeWire-Pulse user session is required.
- The helper loads a [v4l2loopback camera](https://github.com/v4l2loopback/v4l2loopback#options) labeled **PocketBridge** with exclusive capture. Linux assigns the device number. The helper leaves a loaded loopback module in place, including unrelated cameras. It does not grant broad video permissions, modify Secure Boot or install an audio server.
- Optional boot setup enables one systemd unit. It runs only when the loopback module is absent. **Device settings → Disable at boot** removes the startup setting. This keeps the currently loaded driver available until reboot. **Open at login** starts only the user interface and is independent of driver setup.
- Device checks run again after setup. For a failed package operation, check internet access, package lists, DKMS and the matching headers. APT may already have installed some packages. For a signing failure follow your distribution's Secure Boot enrollment process. With a competing loopback driver, [use an explicit dedicated node](LINUX_AV.md#troubleshooting). Close old producers before retrying. Choose **Recheck devices** after fixing the problem.

## Join a call

1. Connect a data cable and enable **USB tethering** in Android settings. Keep the app visible for pairing. USB debugging and ADB are unnecessary. Confirm Linux can browse. `ip route get 1.1.1.1` identifies the interface Linux would use.
2. Scan the QR **in the native window**. Keep the QR private. If an older app cannot read it, select **Use manual code**, scan again and enter all four groups. **Reconnect to this PC automatically** is optional and should be used only on a personal PC.
3. Turn on **Camera** and **Microphone** on Android. Leave HD enabled for 720p. Tap **Start sharing**, grant Android permissions, compare both six-digit numbers and approve on Linux only if they match. There is no number to type in one-scan mode. If the request expires, scan again. Mouse and keyboard access requires a separate desktop approval.
4. Grant camera and microphone access to your call site and select **PocketBridge** for both inputs. If the app listed devices before sharing started, reopen its device menu. Keep desktop playback on headphones or speakers. Choose **Stop sharing** to release the outputs. Use **Quit** to exit the desktop app.

The camera counter measures writes to the virtual device. The desktop preview refreshes at up to eight frames per second to reduce CPU work. The separate call stream targets 30 fps. The microphone meter measures incoming audio. Approximately 50 blocks/s means the receiver is writing 20 ms blocks. The [optional Chrome check](LINUX_AV.md#optional-website-check-on-the-pc) measures what a website actually receives.

## Switch tools without scanning again

Use the matching **0.5.2-alpha test APK and Linux DEB** for this flow. The older 0.5.0-alpha pair predates this change. Start sharing while the Android app is visible.

1. Scan the native Linux QR, select a tool and tap **Start sharing**. Compare the six digits and approve the phone.
2. For **Touchpad** or **Mouse & keyboard**, approve the separate control request on Linux. Some desktops then show a system dialog. Wait for the enabled message before trying the pad.
3. Tap **Stop sharing** on Android. The PC stops accepting input and releases held keys, buttons and pen contact. It remembers approved controls until disconnect. The phone shows **Still connected** and clears your previous selection.
4. Choose **Gamepad**, **Microphone only** or another combination, then tap **Start sharing**. There is no new scan or number comparison. Grant new control permissions on Linux if requested.

| Shortcut | Selected on Android |
| --- | --- |
| Microphone only | Microphone |
| Camera only | Camera |
| Call | Camera and microphone for a PC call app |
| Mic + controls | Microphone, touchpad and keyboard |
| Mouse & keyboard | Touchpad and keyboard |
| Speaker | PC audio playback on the phone |

Switches below the shortcuts let you build other combinations. The standalone tools run separately. Selecting a shortcut does not start capture.

The connected picker expires after **30 idle minutes**. Active sharing has no 30-minute cutoff. **Disconnect** on Android or **Stop and disconnect** on Linux ends the connection. Leaving the app with background mode off, a detected desktop lock or losing the network can also end it. A saved USB pairing can reconnect in standby. The browser dashboard and older versions retain their previous behavior.

## Keep sharing in the background

On Android turn on **Keep sharing in background** before you start. Allow notifications, choose your devices and start sharing while the phone app is visible. Use Home or Back to minimize it. The notification lists active devices. Tap to reopen or choose **Disconnect** to end the connection. This setting is optional and saved locally. Without it, leaving the app ends sharing.

Simple camera, microphone and call sessions can continue while the foreground service is running, even if Android recreates the activity. Keep interactive tools in Recents. Force stop, OS restrictions, a lost connection or another app taking the mic or camera can interrupt a session. Do not rely on a screen lock to end capture. Disconnect explicitly.

On Linux, **Keep running on close** minimizes the connected window. Reopen PocketBridge from your taskbar or app menu. **Quit** exits the receiver. Clear the checkbox to make closing the window exit. A detected desktop lock or suspend still ends the session.

## Control approvals

Choose **Allow** once on Linux for each input mode. You can return to that same tool without approving again on this connection. A different tool like **Drawing tablet** needs its own first approval. When Android is at the connected picker, use **Forget control approvals** on Linux to clear all remembered input decisions. Disconnecting also clears them, even for a remembered phone.

For drawing tablet and gamepad, confirm the Linux system prompt if shown. The DEB can create the selected controller without giving your user account unrestricted input access. See [controller setup](PERIPHERALS.md).

## Use the phone as a remote

On the matching development pair, select **Mouse & keyboard** on the phone, tap **Start sharing**, then approve the matching request on Linux. Try pointing and typing in an empty text editor. [Gestures, keyboard shortcuts and limitations](PERIPHERALS.md#mouse-and-keyboard) explain both X11 and Wayland. Use **Call** for camera and microphone or **Speaker** for PC playback. These presets update selections and never start sharing by themselves.

## Readings, lock and resume

With the matching APK, [phone readings](SENSORS.md) appear under the preview. The native window omits coordinates. [Biometric confirmation](AUTHENTICATION.md) can be requested when saving a PC on Android 11 or later.

The GTK app listens for common screen saver activation signals and [systemd lock and sleep notifications](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html). A signal clears the preview, ends sharing and stops the receiver, including during pairing. A lock request on another seat can also pause this preview. After returning, choose **Recheck devices**. Unlock alone does not resume sharing. Some desktops may not send these notifications in time. Always stop sensitive sharing before leaving your desk. The CLI receiver runs separately.

## Document camera

Enable **Camera** and **Document camera** in the matching Android app. Choose **Microphone** independently. The rear camera sends a fixed-size output. Use **Rotate** for quarter turns, **Crop** for centered 1×, 1.5× or 2× framing, and the Linux preview to check alignment. Torch and center autofocus lock depend on the camera hardware.

**Freeze page** repeats the last encoded image to the desktop. A frozen label appears on both devices. The camera and phone viewfinder stay live. Microphone audio continues if selected. Use **Resume live page** to send new frames. Stop sharing to release the held image. PocketBridge does not save a file. A receiving application can still capture the shared content.

## Phone radios

Use the [phone radio guide](RADIOS.md) for a phone-assisted Bluetooth accessory battery read and Wi-Fi hotspot status while USB tethering is active.

## Trusted Wi-Fi

USB tethering stays the default. For one session on your own Wi-Fi or private LAN, put both devices on the same subnet. Stop any current sharing. Choose **Trusted Wi-Fi…** in the Linux window, select the PC adapter and IPv4 address, then **Use once**. Scan with the matching Android app, choose a feature and tap **Start sharing**. Check the six digits and approve on Linux. No password, Wi-Fi configuration or saved USB credential is exchanged.

The list includes eligible wired and virtual adapters. Select the one connected to your phone's network. A private address alone does not establish trust. Avoid public Wi-Fi. Linux needs iproute2, device-bound sockets and a single private IPv4 address on a non-overlapping subnet. Guest isolation and firewalls can block TCP 8443. Keep your firewall active. Use USB if the path is uncertain. No automatic interface switch occurs.

Choose **Return to USB** before pairing or **Recheck devices** after the local session ends. Unused access expires after five minutes. Disconnect, loss of the selected address or a detected interface change ends the receiver. A new session needs another explicit choice and scan. This mode cannot identify every access point change that preserves the same network details.

## Extended display

Select **Extended display · Sway** on Android, then choose a size and approve on Linux. The [display guide](DISPLAY.md) covers moving a window onto the extra output, rotating the image and removing it. This is a separate workspace for reference material, with a ceiling of 12 fps. The 30 fps target applies to the phone camera.

## Files and text

Select **Files and text** on Android. Use one item per session. The phone offers files up to 32 MiB with a known size, or text up to 4,096 UTF-8 bytes. Neither endpoint reads the clipboard automatically. Stop a call before switching to this mode.

- **Phone to PC** — For files, use **Choose file for PC** before starting the session. After pairing, tap **Offer file to PC** or paste or type a snippet and choose **Offer text to PC**. Review the offer on Linux. Accept a file into a new local path. For text, accept, preview, then choose whether to copy.
- **PC to phone** — Choose **Send a file…** or **Send selected text…** in the Linux window. Review the offer on the phone and choose **Accept for review**. After verification, use **Copy received text** or **Stop and save file…**. Saving opens the [Android document picker](https://developer.android.com/training/data-storage/shared/documents-files) after sharing stops. Check the chosen destination if the provider reports an error.
- **Pause or cancel** — Use **Pause** and **Resume** on Linux during the same connection. Stop sharing to discard an unfinished transfer. A new connection requires selecting and accepting the item again. A saved file or an explicitly copied snippet remains on the receiving device.

Files arrive in bounded chunks and must pass SHA-256 verification. Linux needs a destination filesystem that supports hard links. Existing names are refused. Choose a new path on a local Linux filesystem if saving fails. Treat received files and clipboard contents as untrusted.

## Slide and media controls

Choose **Slide remote** or **Media remote** on the phone. Approve only the requested mode on Linux. For slides, focus the presentation after approving. Next, previous, blank and exit send Page Down, Page Up, B and Escape. They affect whichever app has focus. Media mode sends play/pause, previous, next and stop to the desktop. The player and desktop determine how those keys are handled. These grants cannot send free text. Stop sharing before changing focus or switching modes.

## Desk view

While sharing camera or microphone, tap **Show desk view** on Android. The display shows time, local battery and charging state, connection type and recent Linux output rates. Microphone blocks are 20 ms each. A delayed reading means no recent desktop report. These counters measure device writes. Use the browser probe to check capture. **Hide desk view** leaves the call running. Stop sharing to end the call devices. Keep the app visible or enable background sharing.

## Call diagnostics

The native app checks selected streams automatically. If the phone reports a selection but no stream appears after four seconds, check its permissions. Two seconds without arrivals suggests interruption before Linux. Arrivals without device writes indicate an output problem. The window flags recent skips, under 27 camera fps or 46 microphone blocks/s over two seconds, and five seconds of very low microphone peaks. A quiet room can trigger the last hint. The window resets its measurements on disconnect. An older sender can only be checked after its first sample.

For an independent local browser check, start both devices and click **Test my call**. Move and speak during the five-second sample. Use **Cancel test** to end early. This uses Chrome or Chromium in a temporary Playwright context with a local page. The test selects a single PocketBridge input of each type by exact device ID and refuses ambiguous or missing devices. No recording is saved. A successful sample cannot verify another website's permissions.

The optional browser probe needs Chrome or Chromium and Python Playwright. Automatic diagnostics work without either. To enable the probe with an isolated Python environment when Playwright is missing, install Python venv support and run the following as your regular user.

```sh
python3 -m venv "$HOME/.local/share/pocketbridge/call-check"
"$HOME/.local/share/pocketbridge/call-check/bin/python3" -m pip install 'playwright>=1.50,<2'
```

## Pairing and removal

Reconnect starts in standby. Android stores the remembered credential using Android Keystore protection. On Linux, after disconnecting from a remembered phone, choose **Protect pairing** to move the credential to the login keyring. This requires a running Secret Service. The button disappears after migration. On the command line, stop the receiver before running `pocketbridge --protect-tether` or `pocketbridge --forget-tether`. See [storage and recovery details](SECURITY.md).

Before uninstalling, turn off **Open at login** and optionally choose **Forget phone**. Also choose **Forget trusted PC** on Android. Quit the desktop and remove the package if desired.

```sh
sudo apt remove pocketbridge-usb-test
```

Package removal disables PocketBridge's boot unit. It leaves user settings, shared drivers and audio utilities in place. A temporary driver load normally clears on reboot. If you left login startup enabled, remove only your own PocketBridge entry from Startup Applications. The entry uses TryExec, so it stays inactive while the launcher is absent. Forget a protected pairing before downgrading to an older release that cannot read the keyring reference.

## Troubleshooting

| Symptom | What to try |
|---|---|
| No USB connection | Use a data cable, check Android tethering, and verify a private IPv4 address with an on-link gateway. For ambiguous adapters use the [CLI interface override](LINUX_AV.md#troubleshooting). |
| Receiver stopped | Close other instances. Check port 8443, user permissions on the pairing file, and whether the desktop keyring is unlocked. Choose **Recheck devices**. |
| Preview works but a website sees nothing | Confirm device status, browser permissions and site input selection. The camera appears after the first video frames and the microphone appears after audio starts. |
| No approval prompt | Confirm you installed the desktop DEB and have a working polkit agent in the logged-in session. The desktop never collects your administrator password. |
| Need phone playback, touchpad, tablet or gamepad | See [peripheral controls and permissions](PERIPHERALS.md). For browser file transfer or screen sharing use the [CLI and dashboard](README.md) separately. |
