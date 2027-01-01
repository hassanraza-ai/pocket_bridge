# Phone radios over USB tethering

Use a matched development APK and Linux desktop. Connect USB tethering, select **Phone radios · Bluetooth and hotspot** on Android, pair and approve. This mode runs by itself. Keep PocketBridge visible. Stop sharing before switching to the call or input controls. The app leaves your routes, radio power, existing hotspot and system bonds alone.

## Bluetooth accessories

1. In the Linux window choose **Scan Bluetooth accessories**. Confirm on the phone. Android 12+ may ask for Nearby devices permission. Leave Bluetooth on. Older phones and devices without BLE show unsupported.
2. The phone looks for up to eight connectable Bluetooth Low Energy advertisements for ten seconds. The PC sees shortened display names and temporary handles. Treat names as unverified and potentially personal. PocketBridge never requests an address to identify a device to the desktop. A repeated name can refer to different devices.
3. Select your accessory and click **Read accessory battery**. Approve on the phone. Android connects and reads the standard Battery Level characteristic (0x2A19) of the Battery Service (0x180F). Android may ask about pairing. Decline devices you do not recognize. There are no configurable GATT writes. Many earbuds, watches and other devices lack this readable service.
4. A new scan clears the list. Stop sharing to end discovery or close the GATT connection and clear the session. Remove any Android system bond separately in Settings. Permission to use Nearby devices can also be revoked in Android settings.

The phone retains control of the radio. This first integration is available within PocketBridge. It does not add a controller to Linux Bluetooth settings, forward the HCI interface, or give every Linux app access to all profiles.

## Bluetooth headphones or speakers

Connect a single media headset or speaker in Android before starting PocketBridge. Choose **Speaker** on the phone and approve audio playback in Linux. Select **PocketBridge Phone** as the output of your Linux app. Switch on **Use connected Bluetooth audio** on Android and tap **Enable sound**. A2DP and Android 12+ BLE media devices are eligible. PocketBridge requests that device and checks Android's reported [playback route](https://developer.android.com/reference/android/media/AudioRouting) before sending PC audio to the player. If the device is missing or the route changes, the app attempts to mute. Android may reroute buffered audio during changes. Avoid sensitive playback while testing. This does not forward a headset microphone. Real headset routing, transient audio during removal and latency are unverified.

## Wi-Fi hotspot

On Android 16 (API 36) and newer the panel listens for Android's report of a Wi-Fi tethering interface. **On** means the interface is reported, without guaranteeing client connectivity or upstream internet. **Unknown** means no usable report, including on older Android versions. Linux distinguishes Android versions without this callback, registration failures and a pending report. This describes reporting capability only. The USB connection remains independent. Use **Stop sharing and open wireless settings** on the phone for manual changes. The network may change when you edit tethering settings. No passwords, connected client lists, interface names or hotspot configuration are requested from the phone.

This version cannot export a Wi-Fi adapter to Linux or create an access point through NetworkManager. Check simultaneous USB and Wi-Fi hotspot support on your handset and carrier.

## Test boundary

Automated tests feed synthetic accessory advertisements, hotspot reports and battery readings through the native desktop connection. Validate real RF discovery, permission revocation, unsupported devices, expired prompts, battery data, disconnect cleanup, hotspot changes and simultaneous USB internet on a physical phone before release.

Platform references include [Android BLE](https://developer.android.com/develop/connectivity/bluetooth/ble/ble-overview), [Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions), [Bluetooth architecture](https://source.android.com/docs/core/connect/bluetooth) and [tethered interface reports](https://developer.android.com/reference/android/net/TetheringManager.TetheringEventCallback).
