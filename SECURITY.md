# Trust and permissions

PocketBridge is an experimental local tool for a trusted phone and a single-user computer. It has had a source review and automated tests. It has not had an independent security audit.

## Automatic USB tethering

[USB tethering](TETHER.md) is independent of USB debugging. The Linux receiver watches for one supported private USB network with an on-link default gateway. An explicit interface override trusts your selection. Limit TCP 8443 to the tether. Use a trusted, single-user computer and a phone you control.

On initial pairing the Android app verifies the scanned leaf certificate and the receiver checks a one-use code. **Reconnect to this PC automatically** opts into persistent trust. The receiver generates a random 256-bit secret, transfers it inside the pinned TLS session and replaces any old pairing. The Linux key is stored at `~/.config/pocketbridge/tether.key` with mode 0600. Android uses app-private preferences with backup disabled. Neither store is hardware-backed. Access to either copy can permit impersonation. Do not sync or share these files.

While waiting, the PC sends the current address, leaf fingerprint, nonce and HMAC-SHA256 tag to the tether gateway on UDP 38441. Android verifies the tag before opening a pinned TLS socket and responding with a separate HMAC over the address, pin and nonce. Each accepted session consumes the challenge. The receiver accepts only heartbeats or the start signal in standby. Discovery runs while the Android app is visible. It does not initiate capture. Use **Forget trusted PC** and run `--forget-tether` on the stopped receiver to revoke both copies. Pair again after suspected compromise.

## Direct USB test mode

Only enable USB debugging for a trusted computer. An authorized [ADB](https://developer.android.com/studio/command-line/adb) host has broad access independent of PocketBridge's pairing and capture controls. Use a data cable and keep wireless debugging off. Turn debugging off or revoke the host when done. Never share the authorization prompt, device serial, pairing data or dashboard.

With [direct USB](USB.md), the PC binds both endpoints to IPv4 loopback. The receiver requests a single [reverse mapping](https://android.googlesource.com/platform/packages/modules/adb/+/HEAD/docs/user/adb.1.md) for TCP 8443 with `--no-rebind`. Treat the phone endpoint as reachable by other apps. The Android client still verifies the scanned certificate, IP and date, and the receiver requires a separate code. Stop sharing ends capture. Exit the receiver to close the tunnel. After a crash check `adb -d reverse --list` for a stale mapping before restarting. Do not remove mappings you cannot identify.

## Who can connect

- Run the receiver as an ordinary user. In network mode select only the private address on the tether or trusted LAN. Keep TCP 8443 restricted to the intended connection. Never expose it through port forwarding, an internet tunnel or a public proxy.
- The dashboard listens on 127.0.0.1:8765. Local processes can read pairing information, view incoming content, grant controls and stop the session. Anyone with desktop access is effectively an operator. Avoid shared desktops, untrusted software and browser extensions with access to local pages.
- Host and WebSocket Origin checks separate the dashboard and the phone. The receiver accepts one active sender. An address QR carries a public certificate fingerprint. The separate random code expires after five idle minutes and rotates after disconnect. A captured code could be used before you pair. Keep it out of screenshots and chats.
- Browser clients require an IP-matching certificate trusted by the phone. The temporary certificate mode is for the native clients. Scan directly from your own dashboard. Enter the entire pairing address only if you can verify its source. A replaced QR could direct you to a different computer.
- Outside the opt-in Android tether mode, native clients hold the scanned identity in memory only. Each new session requires a fresh code.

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
