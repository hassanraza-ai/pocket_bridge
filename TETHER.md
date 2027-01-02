# Android USB tethering on Linux

> This guide covers v0.1.1-alpha for rollback. Use the [v0.5.0-alpha desktop guide](DESKTOP.md) for one-scan pairing, system-wide devices and call checks.

Use one data cable for the phone's mobile internet and PocketBridge. This preview needs **no USB debugging, ADB, root access on Android or cloud account for pairing**. The receiver leaves route selection and DNS to Linux. Android controls tethering.

## What happens automatically

After the first pairing, leave the receiver running and open PocketBridge on the phone. Plug in the cable. If Android asks which USB mode to use, choose **USB tethering**. Once Linux has an address and gateway, the receiver detects the adapter and the trusted app connects. A new IP address does not require a new QR. The phone should say **Tether connected · Nothing shared yet**.

You choose what to share and tap **Start sharing**. The camera, microphone and sensors stay off until then. Android may require tethering to be enabled again after unplugging. The app never forces USB settings, starts itself from the background or resumes capture unattended.

## Install the test pair

Download the [Android APK](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/PocketBridge-USB-test-android.apk), [Linux x86-64 DEB](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/PocketBridge-USB-test-linux-x86_64.deb) and [SHA256SUMS](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/SHA256SUMS) to one folder. These [v0.1.1-alpha](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.1.1-alpha) downloads are the matching pair tested on the Android emulator. The earlier v0.1.0-alpha and direct USB test builds lack automatic tethering.

1. Stop any old receiver with Ctrl+C. On an x86-64 Linux PC with glibc 2.35 or newer, open the download folder in a terminal. Verify the two files before installing or running them.

   ```sh
   sha256sum -c SHA256SUMS
   ```

2. Transfer the verified `PocketBridge-USB-test-android.apk` to your phone using file transfer or another trusted method. Open the APK on Android to install **PocketBridge USB Test**. If you temporarily allow installs from your file manager, turn that allowance off afterwards. The debug app has a separate ID ending in `.dev`. Each test run uses a temporary debug signing key. If Android reports a signature conflict, uninstall only the old **USB Test** app first. This clears its remembered PC.
3. To leave your installed alpha untouched, extract the test DEB and start the receiver directly.

   ```sh
   dpkg-deb -x PocketBridge-USB-test-linux-x86_64.deb ./usb-preview
   ./usb-preview/usr/lib/pocketbridge/PocketBridge --tether --open-dashboard
   ```

   If you installed the test DEB instead, launch **PocketBridge USB Tether** or run `pocketbridge --tether --open-dashboard`. The two DEBs use the same system paths and conflict. From a [source environment](README.md#try-the-preview-from-source), run `python bridge.py --tether --open-dashboard`.

## Pair once

1. Enable mobile data, plug in a USB data cable, then enable **USB tethering** in Android's network or hotspot settings. See [Android's tethering guide](https://support.google.com/android/answer/9059108). Check that Linux has internet access. Leave tethering enabled.
2. Find **USB TETHER** in the dashboard on the PC at `http://127.0.0.1:8765`. In the Android test app, scan that QR directly, or use **Enter QR address manually** with the full pairing address.
3. Type the current 16-character code and turn on **Reconnect to this PC automatically** for your own trusted computer. Select **Battery and charging** and tap **Start sharing**. Once paired, the phone should report its battery on the PC. Select **Camera** before starting if you want video. The dashboard preview is independent of [virtual webcam setup](README.md#make-devices-available-to-other-apps).
4. To check reconnection, unplug, wait for the receiver to report the link change, plug back in and re-enable USB tethering if needed. Leave both apps open. The trusted phone should connect without a code. Choose your devices and start sharing again. Load a web page on the PC while watching the preview. If Linux prefers another network, `ip route get 1.1.1.1` shows which interface it would use.

**Stopping and forgetting.** Stop sharing or disconnect on either device. Reopen the Android app or replug to reconnect after an explicit stop. Ctrl+C exits the receiver. Use **Forget trusted PC** on Android and, with the receiver stopped, run the same PC executable with `--forget-tether` to remove the saved pairing on both ends. Only one pairing is remembered. A new enrollment replaces the previous key. See [trust details](SECURITY.md).

## Optional Linux login startup

To make the PC wait for the cable after every login, add the test receiver to your desktop's **Startup Applications**. Use the full path to your extracted executable followed by `--tether --open-dashboard`. For an installed test DEB on an [XDG autostart desktop](https://specifications.freedesktop.org/autostart/latest/), you can instead copy the bundled launcher into your own autostart directory.

```sh
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
cp -n /usr/share/applications/pocketbridge.desktop "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/pocketbridge-usb-tether.desktop"
```

Only do this with the test package installed. The existing alpha launcher starts another mode. To undo login startup, remove the entry you added before upgrading or removing the test package. The receiver opens a terminal and waits for the tether. Leave it running, and avoid starting a second receiver.

## Microphone and touchpad on Linux

The launcher starts in preview mode. To use the phone as an input in other apps and control your pointer, stop the existing receiver with Ctrl+C. Check `echo "$XDG_SESSION_TYPE"`. With the new DEB installed, use **one** command.

```sh
# X11
pocketbridge --tether --open-dashboard --mic --touchpad desktop

# Wayland with access to /dev/uinput
pocketbridge --tether --open-dashboard --mic --touchpad uinput
```

For an extracted DEB, substitute `./usb-preview/usr/lib/pocketbridge/PocketBridge` for `pocketbridge`. The microphone needs working `pactl` and `pacat`. Keep the receiver unprivileged. If the input backend is unavailable, test pairing with just `--tether --open-dashboard` first.

**Scan first, then enter the code.** Scanning again clears the input. The QR identifies the PC and certificate. The separate one-use code appears beside or below it on the PC dashboard as four groups of four characters. Type all four groups in the Android pairing field below the scan buttons. Spaces are optional. The code refreshes every five minutes. Keep it private.

Select **Microphone** and **Touchpad**, tap **Start sharing**, and allow Android microphone access. On your own PC, choose **Allow for this session** in the dashboard. Select PocketBridge as the recording source in your desktop app. [More on touchpad permissions](README.md#optional-touchpad).

## Troubleshooting

| Symptom | Check |
|---|---|
| Phone says Enter the 16-character code | The QR was read. Enter the separate current code from the PC after scanning, then tap Start sharing again. |
| PC waits for a tether | Check `ip -br addr` and `ip route`. Linux must have a private IPv4 address and an on-link default gateway. Automatic detection expects one active RNDIS, CDC Ethernet or CDC NCM adapter. If ambiguous or using another driver, run `pocketbridge --tether-interface NAME --open-dashboard` with the actual tether interface. |
| QR pairs but automatic reconnect fails | Open the Android app in the foreground. A battery saver, VPN, firewall or phone firmware can restrict inbound UDP on port 38441. Scan the current PC QR and use the code again. Check the reconnect switch. |
| PC keeps waiting after Start | Verify that the dashboard says USB TETHER and the phone runs the matching test APK. Check phone-to-PC reachability on TCP 8443 only on the tether interface. Do not expose the port publicly. Check the current code and both clocks. |
| Phone shares but PC has no internet | Verify mobile data and carrier tethering support. Check which network Linux selected for internet traffic. PocketBridge never enables mobile data or edits default routes. |
| Phone only charges | Use a data-capable cable and select USB tethering in Android settings. A charging connection alone has no network link. |

If automatic discovery is unavailable, [manual network pairing](README.md#try-the-preview-from-source) still works on reachable private networks. The [older ADB transport](USB.md) is optional and separate.
