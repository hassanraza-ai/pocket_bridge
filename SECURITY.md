# Trust and permissions

PocketBridge is an experimental local tool for a trusted phone and a single-user computer. It has had a source review and automated tests. It has not had an independent security audit.

## Direct USB test mode

Only enable USB debugging for a trusted computer. An authorized [ADB](https://developer.android.com/studio/command-line/adb) host has broad access independent of PocketBridge's pairing and capture controls. Use a data cable and keep wireless debugging off. Turn debugging off or revoke the host when done. Never share the authorization prompt, device serial, pairing data or dashboard.

With [direct USB](USB.md), the PC binds both endpoints to IPv4 loopback. The receiver requests a single [reverse mapping](https://android.googlesource.com/platform/packages/modules/adb/+/HEAD/docs/user/adb.1.md) for TCP 8443 with `--no-rebind`. Treat the phone endpoint as reachable by other apps. The Android client still verifies the scanned certificate, IP and date, and the receiver requires a separate code. Stop sharing ends capture. Exit the receiver to close the tunnel. After a crash check `adb -d reverse --list` for a stale mapping before restarting. Do not remove mappings you cannot identify.

## Who can connect

- Run the receiver as an ordinary user. In network mode select only the private address on the tether or trusted LAN. Keep TCP 8443 restricted to the intended connection. Never expose it through port forwarding, an internet tunnel or a public proxy.
- The dashboard listens on 127.0.0.1:8765. Local processes can read pairing information, view incoming content, grant controls and stop the session. Anyone with desktop access is effectively an operator. Avoid shared desktops, untrusted software and browser extensions with access to local pages.
- Host and WebSocket Origin checks separate the dashboard and the phone. The receiver accepts one active sender. An address QR carries a public certificate fingerprint. The separate random code expires after five idle minutes and rotates after disconnect. A captured code could be used before you pair. Keep it out of screenshots and chats.
- Browser clients require an IP-matching certificate trusted by the phone. The temporary certificate mode is for the native clients. Scan directly from your own dashboard. Enter the entire pairing address only if you can verify its source. A replaced QR could direct you to a different computer.
- Native clients hold the scanned identity in memory. There is no remembered-device list, persistent client key or automatic reconnection. This preview deliberately avoids long-lived secrets. A future remember-device option would require platform key storage, per-device revocation and a fresh permission review.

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
