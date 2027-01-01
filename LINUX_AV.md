# Linux call preview · Android over USB tethering

> Prefer the native app? See [Linux desktop and automatic device setup](DESKTOP.md). This page covers the separate CLI, manual provisioning, performance checks and hardware acceptance.

**Goal** — Select PocketBridge as both camera and microphone on a call website while Linux uses the same cable for mobile internet. Keep Android and the receiver open. No ADB, Android root access, USB debugging or browser extension is needed. The PC needs a virtual camera driver and a compatible desktop audio service.

This guide covers the development APK and DEB. [The published alpha](TETHER.md) has older capture and launcher behavior. [Measurements](PROGRESS.md) separate the Linux device benchmark from Android emulator tests. A real phone and a mobile network still need testing.

## 1. Try the matching test packages

Use your own trusted phone and PC. This is a temporary Android debug build for Android 8+ and a Linux x86-64 build for glibc 2.35+. Pick a successful [USB tether and cable virtual tests run](https://github.com/hassanraza-ai/pocket_bridge/actions/workflows/usb-test.yml) on main that includes the packaged Linux tests. Sign into GitHub, download **PocketBridge-Linux-AV-preview** under Artifacts and extract it into a fresh folder. Test bundles expire after 14 days.

Stop the old receiver. In the extracted folder, verify both checksums before opening either file. Test the DEB without replacing an installed version.

```sh
sha256sum -c SHA256SUMS
dpkg-deb -x PocketBridge-USB-test-linux-x86_64.deb ./av-preview
receiver="$PWD/av-preview/usr/lib/pocketbridge/PocketBridge"
```

Transfer the verified `PocketBridge-USB-test-android.apk` using a trusted method and install **PocketBridge USB Test**. Turn off any temporary permission to install unknown apps afterwards. The debug package ends in `.dev`. A different temporary signing key may require removing the earlier **USB Test** app first. That erases its pairing. Keep the previous matched pair if you want to roll back.

The test DEB conflicts with the earlier installed `pocketbridge` package. If you already installed the development DEB, use `receiver=/usr/bin/pocketbridge` for this CLI guide. Quit the native window before launching the CLI. Run the receiver as your ordinary desktop user.

## 2. Prepare the PC

On Ubuntu or Debian, install only the missing prerequisites. These steps change the PC's kernel module installation. Follow your distribution's instructions if using a custom kernel or Secure Boot. Keep Secure Boot enabled.

```sh
sudo apt install "linux-headers-$(uname -r)" v4l2loopback-dkms pulseaudio-utils
pactl info
pacat --version
lsmod | grep v4l2loopback
ls -l /dev/video* 2>/dev/null
```

Use the desktop's existing PulseAudio server or [PipeWire-Pulse](https://docs.pipewire.org/page_man_pipewire-pulse_1.html). If `pactl info` fails, fix the user session first. Do not start a second audio server.

Only if the module is unloaded and video42 is free, create one dedicated [v4l2loopback camera with exclusive capture](https://github.com/v4l2loopback/v4l2loopback#options).

```sh
sudo modprobe v4l2loopback devices=1 video_nr=42 card_label=PocketBridge exclusive_caps=1
cat /sys/devices/virtual/video4linux/video42/name
test -w /dev/video42 && echo "Camera node is writable"
```

This load applies to the current boot. With a module already in use, leave other cameras in place. Ask the system administrator to provision a separate loopback node using the installed driver's device management tools. Use the real node number throughout. Check device access through your distribution's video permissions. Never make the node world writable. A missing header package, failed DKMS build or untrusted module signature needs distribution-specific attention before continuing with video.

## 3. Connect and pair

1. Plug in a data cable. Turn on mobile data and **USB tethering** on the phone. Confirm that the PC can browse. `ip route get 1.1.1.1` shows which interface Linux would use. If Wi-Fi or a VPN wins, a successful web request alone cannot prove that the cable carried it.
2. In the terminal where you set `receiver`, run the checks and launch the receiver.

   ```sh
   "$receiver" --tether --system-devices --check
   "$receiver" --tether --system-devices --open-dashboard
   ```

   The check reports missing prerequisites and exits before opening media devices. The normal launcher can still offer the available output or dashboard preview if one device is missing. The receiver leaves Linux routes and DNS alone.

3. Scan the **USB TETHER** QR on your own dashboard at `http://127.0.0.1:8765`. **The QR identifies the PC. Enter all four groups of the separate 16-character code on the phone.** Never send anyone the code, QR or a screenshot of them. Select **Reconnect to this PC automatically** only on a trusted machine.
4. Enable **Camera** and **Microphone**. Leave **HD · 720p at 30 fps** on for the first run. Tap **Start sharing** and grant the Android permissions. Keep PocketBridge in the foreground. Wait for the camera and microphone output counters on the PC.
5. Open the site or call app, grant the usual camera and microphone permissions and choose **PocketBridge** for both. Use headphones while testing. The exclusive camera becomes a capture device once video arrives. The audio source appears after microphone packets arrive. Refresh a stale device list or reopen the call settings after sharing starts. Some apps or sandboxes filter virtual devices.
6. Keep browsing while talking and moving in view of the camera. Stop sharing from the PC or phone. Confirm the live picture and audio stop, then close the call. A trusted reconnect goes to standby. You still choose when to start capture.

## Troubleshooting

| Observation | Next check |
|---|---|
| Waiting for USB | Check `ip -br addr` and `ip route` for a private IPv4 address and on-link gateway. With several adapters, replace `--tether` with `--tether-interface NAME` for the actual USB interface. See [tether troubleshooting](TETHER.md). |
| Preview works but the website has no devices | Check the terminal and dashboard. Automatic mode requires one writable virtual node labeled exactly PocketBridge. Close other producers. Check `pactl list short sources` during sharing. Select the source ending in `_mic`, never the temporary playback sink. |
| Custom loopback name or several cameras | For a verified, dedicated loopback only, use `"$receiver" --tether --camera --camera-device /dev/video42 --mic --open-dashboard`. Use the actual node. Omit the audio or camera flags for a single output. Use `--tether --open-dashboard` for preview alone. |
| Output disappears on reconnect | Close old consumers before restarting. Some [exclusive drivers have reopen issues](https://github.com/letmaik/pyvirtualcam/issues/61). Check that the device still exists after reboot. Restart the receiver after changing the driver setup. |
| Stutter | Compare **Incoming fps** with **Virtual camera** writes per second. Incoming fps estimates dashboard traffic. If both are low, try brighter light. Stop sharing, switch off HD and reconnect at 480p. If only writes fall, check driver contention and CPU load. The microphone normally writes about 50 blocks/s. Growing skip counts indicate a problem. |
| Audio reaches the meter only | Check the audio service under your login. Confirm the virtual microphone is selected and unmuted in the site and system settings. Check that no desktop playback is directed to the temporary sink. |

[CameraX frame-rate selection](https://developer.android.com/reference/androidx/camera/core/Preview.Builder#setTargetFrameRate(android.util.Range)) is a request. The phone's camera, lighting, JPEG encoder, heat and USB link all affect delivery. A driver advertising 30 fps and a dashboard displaying 30 fps are insufficient evidence of 30 distinct pictures reaching a call.

## Optional website check on the PC

You can measure both inputs before joining a call. Close apps using the camera, keep sharing on the phone, and run [check_call.py](qa/check_call.py) from this repository on your Linux desktop. This developer check needs Python 3.12, Playwright and Chrome or Chromium. Use an isolated Python environment. If the browser is missing, install Chromium with `python -m playwright install chromium` inside that environment.

```sh
python3 -m venv .venv-call
. .venv-call/bin/activate
python -m pip install playwright
python qa/check_call.py --test-camera-and-mic
```

The flag grants the temporary browser session permission to read the camera and microphone for this check. The script picks one specifically named PocketBridge device of each type and fails on missing or ambiguous devices. It serves a test page inside Playwright, blocks other page requests, and prints only measurements. It does not save images or audio. It tests direct browser capture, which can differ from your usual browser profile or a conferencing service.

Move in good light and speak regularly for 20 seconds.

- **browserFps** measures delivered frames. **advertisedFps** comes from the video track settings. A large difference can indicate a bottleneck.
- **changedPreviewFps** estimates how often a small preview changed. A still scene can lower it and sensor noise can raise it. The synthetic benchmark uses exact frame IDs for this reason.
- **p95FrameGapMs** gives the interval that 95% of consecutive browser frames met or beat. The target is at most 50 ms. Look for long pauses in **maxFrameGapMs**.
- **aboveMinus50dB** counts signal probes above −50 dBFS. Check it against **audioProbes** and **loudestRmsDbfs**. A null peak means no signal was measured. This check cannot establish speech quality or lip sync.

## Physical acceptance and cleanup

Record the build hash, handset and Android version, kernel, audio service, browser, desktop session, resolution and lens. Keep personal data, pairing values and IP addresses out of reports. Record these observations for [the release gates](ROADMAP.md).

- Compare incoming and output fps, audio blocks/s and changes in skip counts at minutes 1, 10 and 30. Include a browser call and an independent consumer such as OBS. Inspect moving video and speech at the receiving end. Check sync with a clap at the beginning and end. Note heat and battery drain.
- Check the route before, during and after the call. Confirm simultaneous mobile browsing, then repeat with 480p. Test stopping, declining a permission, unplugging, reconnecting after an IP change and forgetting the computer.
- During sharing, apps with access to the virtual devices can consume their media. Use a trusted single-user session. On normal stop the receiver closes the camera producer and removes its audio modules. The driver can remain loaded. Check `pactl list short sources` and the phone indicators. After a crash, inspect `pactl list short modules` and remove only confirmed leftover PocketBridge modules for the stopped process, source first.
- Quit the receiver with Ctrl+C. To revoke trust, use **Forget trusted PC** on Android and `"$receiver" --forget-tether` on the PC with the receiver stopped. Remove the extracted preview directory and test APK if finished. Extracting the DEB leaves installed application packages untouched. If you loaded a dedicated module only for this test, a reboot clears that temporary load. Leave shared drivers alone.
