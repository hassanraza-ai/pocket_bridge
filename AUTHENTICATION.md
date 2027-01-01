# Phone-assisted authentication

## Confirm one pairing on Android

In the development app on Android 11 or later, scan the PC's tether QR, verify the displayed PC address and enter the separate code from that screen. Enable **Reconnect to this PC automatically**, then select **Confirm this save with biometrics**. Choose what to share and press **Start sharing**. The Android system prompt identifies the PocketBridge action and shows the selected address. Reject the prompt if you did not start it or the address is unexpected.

The optional check uses Android's [BiometricPrompt](https://developer.android.com/identity/sign-in/biometric-auth) with a strong biometric. The app receives the result locally. The receiver gets no fingerprint, image, template or biometric result. PocketBridge never enrolls a biometric or changes any lock-screen setting.

- The app consumes one decision for that scanned peer. It expires after 30 seconds. Cancellation, leaving the foreground, a changed peer, a changed code or unavailable strong biometrics cannot authorize the requested save. If confirmation is unavailable, disable automatic reconnection to pair for one session.
- The check applies to **one save**. A person already using an unlocked phone can leave the option unchecked. It does not require a biometric for later idle reconnects. Sharing still requires a fresh user action. The PC cannot treat this local UI event as proof of identity.
- If the phone is lost, stop sharing and choose **Forget phone** on the PC. If the PC is lost, use **Forget trusted PC** on Android. When both are available, forget on each side before pairing again. See [trust and recovery](SECURITY.md).

## Websites and computer sign-in

For sites that offer [cross-device passkeys](https://fidoalliance.org/passkeys/), use the site's own sign-in flow and the browser's phone option. Review the site and account in the system prompt. The PocketBridge QR is only for pairing peripherals. It cannot complete a website sign-in. A camera or microphone permission grants no authentication authority.

There is no PAM module, Windows credential provider, custom login service or fingerprint-reader emulation. Any future desktop sign-in work needs separate authorization, an isolated test account, an independent recovery path and a security review. A platform authenticator must bind approval to the actual relying party, session and single-use challenge. Verify expiry, substituted origins, cancellation, lost-device revocation and recovery before considering distribution.
