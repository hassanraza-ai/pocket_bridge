Use the **Android APK and a matching Linux DEB**. Run `uname -m` on Linux. Use x86_64 for an x86_64 PC, or arm64 for aarch64. [Installation guide](https://github.com/hassanraza-ai/pocket_bridge/blob/main/DESKTOP.md).

- Scan once in the Linux desktop window, start a feature and compare the six digits. On Android, **Stop sharing** releases the current devices and opens the picker. Start another tool without a new scan. **Disconnect** ends the connection. Keep the app visible. The picker expires after 30 idle minutes.
- Choose Microphone only, Camera only, Call, Mic + controls, Mouse & keyboard or Speaker. Customize compatible devices below the presets.
- Pairing and input consent are separate. Choose **Allow mouse and keyboard** on Linux and confirm any system dialog. The phone rechecks approval and reports a timeout, decline or unavailable device. Compatible Wayland desktops can use the Remote Desktop portal for pointer and keyboard control when uinput is inaccessible. Gamepad and drawing tablet still need uinput.
- USB tethering can continue to carry internet. No ADB or USB debugging required.

The APK uses a temporary debug key. If Android rejects an update, removing the old PocketBridge USB Test app clears its data and saved pairing. Verify the package hashes against SHA256SUMS. Stop old receivers before upgrading.

Automated checks include Android 14 on an emulator, input to a separate Linux app, tool switching, Linux virtual audio and camera tests, and a private simulated portal. Physical hardware and individual desktop permission dialogs still need testing.

AppImages, Windows and Apple downloads remain on [v0.5.0-alpha](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.5.0-alpha).
