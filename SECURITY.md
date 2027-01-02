# Trust and permissions

PocketBridge is an experimental local tool for a trusted phone and a single-user computer. It has had a source review and automated tests. It has not had an independent security audit.

## Automatic USB tethering

[USB tethering](TETHER.md) is independent of USB debugging. The Linux receiver watches for one supported private USB network with an on-link default gateway. An explicit interface override trusts your selection. Limit TCP 8443 to the tether. Use a trusted, single-user computer and a phone you control.

On initial pairing the Android app verifies the scanned leaf certificate and the native desktop checks a single-use invitation. The native QR contains a private invitation valid for up to two minutes. Keep it out of screenshots. Compare the six digits on both devices, then approve locally within 30 seconds. Decline unexpected or mismatched requests. A second valid scan while waiting cancels both. Manual mode and the browser dashboard use a separate one-use code. **Reconnect to this PC automatically** opts into persistent trust. The receiver generates a random 256-bit secret, transfers it inside the pinned TLS session and replaces any old pairing. Access to either copy can permit impersonation. Do not sync or share these files.

- Android stores the credential encrypted using an app-specific AES-GCM key in [Android Keystore](https://developer.android.com/privacy-and-security/keystore). Hardware support depends on the handset. The app migrates an earlier plaintext preference on read, removes unreadable state and requires pairing again if the key is lost. Forgetting removes the saved value and attempts to delete its key. The credential must be available to the running app during authenticated discovery.
- Linux initially stores the credential in `~/.config/pocketbridge/tether.key` with mode 0600. Use **Protect pairing** while disconnected or `pocketbridge --protect-tether` with the receiver stopped. [Secret Service](https://manpages.debian.org/bookworm/libsecret-tools/secret-tool.1.en.html) is optional. Migration verifies a readback before replacing the file with an opaque item reference. The secret goes through a subprocess pipe. A locked or missing keyring stops automatic restoration. Unlock it and retry. Forget removes the corresponding keyring item before removing the reference. If the keyring is permanently lost, forget the PC on Android, close all receivers and have the account owner remove only the orphaned reference. A reference alone cannot authenticate. The keyring does not protect against a compromised, unlocked user session.

### Native Linux desktop

The GTK window starts a receiver with an inherited Unix socket pair. Native mode omits the HTTP dashboard on port 8765. The socket carries pairing information, preview frames, counters and stop requests. Closing the parent connection ends the receiver. The regular CLI still offers its local web interface. Apps with permission to use system media devices can consume shared inputs.

The desktop runs without root privileges. The installed DEB provides a root-owned, isolated Python helper with three fixed actions. It is invoked after a setup review using [pkexec](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html). It accepts only install, install with boot startup, or disable boot startup. It does not take arbitrary package names, driver paths or commands. Boot loading and opening the app at login are separate opt-ins. See [setup and removal](DESKTOP.md).

### Mouse and keyboard

Typing and dragging require matching development apps. **Allow keyboard** lets the phone type in any focused application, including a terminal. **Allow mouse and keyboard** also lets it click controls. An approved phone could execute commands with your privileges. Approve only a device you control. Keep sensitive windows closed and never type credentials through this preview. **Stop sharing** pauses control. **Disconnect** revokes all input grants. A fresh pairing or reconnect needs fresh approval.

The GTK app grants typing using a one-use request on its private receiver channel. A touchpad grant alone cannot authorize a keystroke. The receiver checks text length and key operations, releases modifiers and times out held drags. The phone waits for acknowledgement without resending text. The input mode keeps no keystroke log and does not use the clipboard. The Android keyboard and target PC application may independently store input.

### Native speaker and controls

[Linux peripheral sessions](PERIPHERALS.md) remember each explicitly approved input mode only on the same connection. Phone speaker receives whatever is routed to its output, even when muted on Android. Input control can interact with unrelated programs. Use **Forget control approvals** while idle, or disconnect to revoke all remembered control grants. These do not survive reconnect. Portal and helper-backed controllers may remain open in a neutral state while idle. The controller helper creates only the selected device and drops administrator privileges before reading reports. It does not grant ongoing access to /dev/uinput.

### Background sessions

Opting into background mode can keep the mic, camera or selected sensors active after leaving the phone screen. The [Android foreground service](https://developer.android.com/develop/background-work/services/fgs/service-types) uses the selected service types, starts while the app is visible and offers a notification action to disconnect. On Linux, closing a connected window can minimize it. Use Disconnect or Quit to stop sharing.

### Sensor and pairing choices

[Motion and location clients](SENSORS.md) require separate optional tokens. Neither token protects the CLI dashboard itself. Use a trusted single-user account and quit the receiver after use. The native GTK window does not open a dashboard listener. It stops its receiver when it observes a supported lock or suspend signal. Desktop coverage varies.

[Optional biometric confirmation](AUTHENTICATION.md) is checked locally on Android when saving this PC. It cannot authenticate to a website or operating system.

### Reconnection

While waiting, the PC sends the current address, leaf fingerprint, nonce and HMAC-SHA256 tag to the tether gateway on UDP 38441. Android verifies the tag before opening a pinned TLS socket and responding with a separate HMAC over the address, pin and nonce. Each accepted session consumes the challenge. The receiver accepts only heartbeats or the start signal in standby. Discovery runs while the Android app is visible. It does not initiate capture. Use **Forget trusted PC** and run `--forget-tether` on the stopped receiver to revoke both copies. Pair again after suspected compromise.

## Additional native grants

- **Phone radios** — Bluetooth discovery and each supported battery read need separate phone approvals. Names may identify bystanders or be misleading. Linux receives temporary handles. Android retains bonding and route control. Hotspot reporting exposes state and reporting availability only. See [phone radio permissions](RADIOS.md).
- **Extended display** — Explicit desktop consent creates an independent Sway output. All content on it, including notifications, is visible on Android. No input authority is implied. Verify the [layout after a crash](DISPLAY.md#limits-and-recovery).
- **Selected transfers** — Review the destination and item on both devices. File names and size are visible before acceptance. Text is previewed only after acceptance. Linux writes a private temporary file in the destination directory and links the verified result without overwriting. An abnormal exit can leave a hidden partial file. Android uses a private temporary descriptor for received files and requests an export destination after stopping. Document providers, keyboards, clipboard managers and system backups may retain copies. The digest checks consistency with the sender's bytes. It cannot establish that a file is safe.
- **Slide and media controls** — Each grant allows four actions, with no text, modifiers or key holds. Actions follow desktop focus or media bindings. A slide shortcut in the wrong app may edit a document or trigger another action. Revoke by stopping.
- **Desk view** — Optional live output rates go to the paired phone. The clock and power indicator use local phone state. This feature does not request notification history.
- **Trusted Wi-Fi** — Choosing a private adapter opens a temporary TLS service on TCP 8443 for that subnet. Other hosts on that network can try to connect. The phone must scan the single-use invitation and the desktop must approve the comparison. There is no automatic reconnect, USB secret enrollment, manual code or public dashboard in this mode. Stop before roaming. Linux checks address, subnet and interface identity periodically and carrier changes where visible. A local network may change without those values changing. Restrict the network yourself and keep the firewall enabled.

## Direct USB test mode

Only enable USB debugging for a trusted computer. An authorized [ADB](https://developer.android.com/studio/command-line/adb) host has broad access independent of PocketBridge's pairing and capture controls. Use a data cable and keep wireless debugging off. Turn debugging off or revoke the host when done. Never share the authorization prompt, device serial, pairing data or dashboard.

With [direct USB](USB.md), the PC binds both endpoints to IPv4 loopback. The receiver requests a single [reverse mapping](https://android.googlesource.com/platform/packages/modules/adb/+/HEAD/docs/user/adb.1.md) for TCP 8443 with `--no-rebind`. Treat the phone endpoint as reachable by other apps. The Android client still verifies the scanned certificate, IP and date, and the receiver requires a separate code. Stop sharing ends capture. Exit the receiver to close the tunnel. After a crash check `adb -d reverse --list` for a stale mapping before restarting. Do not remove mappings you cannot identify.

## Who can connect

- Run the receiver as an ordinary user. In network mode select only the private address on the tether or trusted LAN. Keep TCP 8443 restricted to the intended connection. Never expose it through port forwarding, an internet tunnel or a public proxy.
- The dashboard listens on 127.0.0.1:8765. Local processes can read pairing information, view incoming content, grant controls and stop the session. Anyone with desktop access is effectively an operator. Avoid shared desktops, untrusted software and browser extensions with access to local pages.
- Host and WebSocket Origin checks separate the dashboard and the phone. The receiver accepts one active sender. An address QR carries a public certificate fingerprint. The separate random code expires after five idle minutes and rotates after disconnect. A captured code could be used before you pair. Keep it out of screenshots and chats.
- Browser clients require an IP-matching certificate trusted by the phone. The temporary certificate mode is for the native clients. Scan directly from your own dashboard. Enter the entire pairing address only if you can verify its source. A replaced QR could direct you to a different computer.
- Outside the opt-in Android tether mode, native clients hold the scanned identity in memory only. Each new session requires fresh pairing.

## What each option grants

| Capability | Consent and scope | How to end access |
|---|---|---|
| Camera and microphone | Selected phone permissions after a sharing gesture. The QR scanner uses camera access locally. Optional virtual devices can be consumed by other PC applications. | Stop, close the sender, revoke OS permissions and check the virtual devices disappeared. |
| Motion | Acceleration and rotation can reveal activity. The optional loopback bearer token gives a separate local process motion-only access. | Stop sharing. Restart the receiver without the token to revoke subscriptions. |
| Location and battery | Separate toggles. Approximate coordinates can still identify an area. Precise location requires a second selection. | Stop and revoke the phone's location permission. Dashboard fields expire after a minute without updates. |
| Touchpad | Receiver flag and a dashboard grant allow pointer actions anywhere in the user session. This can activate unrelated apps or dialogs. | Revoke or close the granting tab. Disable the flag on restart. |
| Gamepad | Separate pairing and grant. Apps can act on controller input even when their windows are in the background. | Revoke, close the granting tab or stop. A report timeout releases active controls. |
| Files | Receiver flag, one browser on each side, per-file offer and acceptance. Names and sizes are shown before acceptance. Saved files remain on the recipient. | Close the channel or stop. Only open content from trusted sources. |
| Display and speaker | PC user selects a source. Audio may contain other people or notifications. Direct WebRTC can use another network interface. | End sharing in the browser picker, close the presenting tab or stop. |

A regular dashboard tab can close without stopping a phone's camera, microphone or sensors. Use **Stop sharing** first. The phone stops on loss of acknowledgements while its event loop is running. Sleep or a frozen process can delay cleanup. Verify capture indicators independently.

## Revoke or recover

Stop the receiver to disconnect clients. Restarting with `--ephemeral` generates a new certificate and invalidates the previous scan. For a compromised static server key, retire that certificate and key, issue a new pair from a trusted source and update the clients. Remove any development CA from devices that no longer need it. Manually saved files, screenshots, other apps' recordings and clipboard contents remain outside receiver control.

The receiver bounds pending pairings, packet sizes and output queues. It cannot guarantee availability on a hostile network or prevent an authorized recipient from recording. Optional OS drivers run outside the protocol boundary. Review their provenance and maintenance status independently. Keep optional adapters disabled until needed.

When reporting problems privately to the maintainer, include the revision, OS, feature and redacted error. Omit credentials, IPs, screenshots of the dashboard, media, coordinates, filenames and private keys. Do not post sensitive reproductions to a public issue.

Review references include the [OWASP WebSocket guidance](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html) and [MDN Permissions Policy documentation](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy). Browser enforcement varies. Test with the intended browser and OS.
