Install **both the APK and the Linux DEB**. Choose x86_64 for most PCs, or arm64 for aarch64. [Setup guide](https://github.com/hassanraza-ai/pocket_bridge/blob/main/DESKTOP.md).

## Switch tools on one connection

- Scan once. Approve each input mode once per connected phone. **Stop sharing** on Android releases held input and returns to the picker. Pick the same control again without repeating its approval.
- **Forget control approvals** in the idle Linux window clears permissions while keeping the connection. Disconnect, idle expiry and detected PC lock also clear them. A remembered phone must get new permissions after reconnect.
- **Allow drawing tablet** and **Allow gamepad** can now open a Linux authorization prompt. When the desktop lacks direct access to uinput, the installed helper creates only the selected device and drops privileges before reading reports. No permanent device access changes. Requires Linux uinput and a working system authorization agent.

## Keep sharing in the background

On Android, turn on **Keep sharing in background** before starting and allow notifications. Home and Back minimize the app. Tap the notification to return or **Disconnect** to stop everything. Simple microphone, camera and call sessions can also survive activity recreation. Keep interactive tools in Recents. Android Force stop, OS restrictions and loss of connection can interrupt sharing.

The Linux window minimizes on close while connected. Use **Quit** to exit or uncheck **Keep running on close** to restore the previous behavior.

The APK uses a temporary debug key. A signature mismatch may require removing the older test app, clearing saved pairings and app data. Verify checksums. This prerelease uses virtual tests. Physical devices, individual Linux authorization dialogs and phone power-management behavior still need testing.

Other platform downloads remain on [v0.5.0-alpha](https://github.com/hassanraza-ai/pocket_bridge/releases/tag/v0.5.0-alpha).
