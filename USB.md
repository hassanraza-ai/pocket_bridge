# Direct USB preview for Android and Linux

For USB tethering **without debugging or ADB**, use the [automatic USB tethering guide](TETHER.md). This page covers the optional debugging tunnel.

If Android starts sharing but the desktop keeps waiting, first check which mode you are using.

| Mode | How it connects | What you need |
|---|---|---|
| USB tethering or Wi-Fi | The phone connects to the PC's private IP on TCP 8443. | Both devices can reach each other on that interface. No USB debugging. Supported by the public alpha. |
| Direct USB | Android Debug Bridge (ADB) carries traffic through the USB data cable to a receiver listening on the PC's loopback address. | A trusted PC, a data cable, an authorized Android device, and the matching test APK and receiver. |

The direct connection does not use an internet relay or require an inbound firewall rule. PocketBridge leaves your internet routes alone. Some phones reset the USB connection when you change tethering settings. If you also want internet over the cable, enable tethering **before** you start the receiver. Your phone's ability to run tethering and debugging at the same time still needs a hardware check.

## Try it without replacing the alpha

1. Stop the existing receiver with Ctrl+C. Close the old dashboard. Download the [APK](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/PocketBridge-USB-test-android.apk), [DEB](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/PocketBridge-USB-test-linux-x86_64.deb) and [checksums](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.1.1-alpha/SHA256SUMS) from the same public preview.
2. Place all three files in a fresh folder. On x86-64 Debian or Ubuntu with glibc 2.35 or later, run these commands in that folder. Stop if either checksum fails. Extracting the DEB avoids replacing the installed alpha. The two DEBs use the same system paths.

   ```sh
   sha256sum -c SHA256SUMS
   dpkg-deb -x PocketBridge-USB-test-linux-x86_64.deb ./usb-preview
   ```

3. Install [Android Platform Tools](https://developer.android.com/studio/command-line/adb) on the computer. On Debian or Ubuntu, use `sudo apt install adb` if needed. On Android, enable **USB debugging** in Developer options. Connect one phone with a data cable. Unlock it and approve the debugging prompt only for your own trusted PC. Debugging grants the PC broad access to your device.
4. Run `adb devices`. Expect one USB device marked `device`. Install the verified test APK on that phone with `adb -d install PocketBridge-USB-test-android.apk`. This debug app has a separate ID ending in `.dev` and appears as **PocketBridge USB Test**. A new CI build can have a different debug signing key. If required, uninstall only the previous USB Test app after checking its identity.
5. Run the extracted receiver as your regular user. The first command checks the device and local setup. The second starts the tunnel and opens the dashboard.

   ```sh
   ./usb-preview/usr/lib/pocketbridge/PocketBridge --usb --check
   ./usb-preview/usr/lib/pocketbridge/PocketBridge --usb --open-dashboard
   ```

   Alternatively, start that executable without arguments and choose **U**. From source, use `python bridge.py --usb --open-dashboard` with the [receiver dependencies](README.md#try-the-preview-from-source).
6. On the PC, look for **DIRECT USB** at `http://127.0.0.1:8765`. Open **PocketBridge USB Test** on Android and tap **Scan computer QR**. Only scan your own current dashboard. For manual entry, expand **Enter the pairing address manually** on the PC and enter the complete address including its fingerprint in the app.
7. Enter the separate 16-character code. Select **Battery and charging** and tap **Start sharing**. Expect **Phone connected** and a battery reading. For video, select **Camera** before starting and grant camera permission. The dashboard preview works independently of a [virtual webcam driver](README.md#make-devices-available-to-other-apps). Keep the app visible.
8. Tap **Stop sharing** to end capture. Use Ctrl+C on the PC to end the receiver and remove its tunnel. Turn off USB debugging when finished and revoke authorization if appropriate.

## If the PC still waits

| What you see | What to check |
|---|---|
| No USB device or `unauthorized` | Unlock the phone, approve the PC, and try another data cable or port. Charging alone is insufficient. For `no permissions`, check Linux Android USB rules and user permissions. |
| Port busy | Stop the old receiver. Check `adb -d reverse --list`. PocketBridge refuses to replace an existing mapping. Avoid deleting unrelated tunnels. |
| The phone reports a missing device or code | Choose at least one feature and enter the current code. Codes expire after five minutes. Check your selections again after a failed attempt. |
| The PC reports a rejected code | The phone reached the receiver. Enter the current code from this dashboard. |
| Certificate or USB tunnel error | Verify both clocks. Reconnect the cable, restart the test receiver, and scan its new QR. Restart after changing USB modes. |
| The dashboard says LOCAL NETWORK | For tethering, select the PC's private address on the tether interface. Avoid the phone gateway and other adapters. Check TCP 8443 on that interface only. For direct USB, start the test receiver with `--usb`. |

## Virtual check

The [workflow](.github/workflows/usb-test.yml) installs the Linux DEB on a disposable VM and the debug APK plus instrumentation on an Android 14 emulator. It uses the manual pairing field to supply the dashboard QR payload and tests an incorrect code followed by a valid one, emulated camera frames, battery telemetry, stop, code rotation and tunnel cleanup. It repeats the test on a private IPv4 address without an ADB reverse mapping. This leaves the optical QR scan, physical USB authorization, tether coexistence and device-specific cameras for [hardware testing](HARDWARE.md).
