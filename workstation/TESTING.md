# PocketBridge Studio for Windows and Mac

These are test builds. Use a trusted private network and a matching PocketBridge Android client. No system drivers are installed. Do not expose port 8443 to the internet.

- Windows x64 includes a per-user installer and a portable ZIP. Extract the entire ZIP before starting PocketBridge. Keep the Compatibility directory beside the Flutter executable.
- macOS includes separate Intel and Apple silicon archives. Extract the whole archive. The app uses a local development signature and lacks Apple notarization. If macOS policy blocks it, use a local development build or wait for a signed release.
- Start with preview only. Enable USB tethering on Android or use trusted Wi-Fi. Pick the private address assigned to that adapter. Scan in Android, select devices, start sharing and compare the numbers before approving. Direct USB debugging is unnecessary for tethering.
- Before opening a connection, use Find devices for optional virtual camera and audio routing. On Windows, select a registered OBS or Unity camera and explicitly confirm a supported VB-Audio playback endpoint. Select the matching recording endpoint in the meeting app. On Mac the installed-camera choice tries the existing virtual camera backend when video starts. Mac audio preview shows the meter. Existing explicit command-line audio routing remains in Compatibility.
- Approve input only if you initiated it. macOS may require Accessibility approval. Stop sharing to switch tools within the same session. Disconnect to revoke grants. Close the app to stop the receiver.
- For the browser dashboard, existing command-line flags, or optional direct ADB mode use Compatibility/PocketBridge.exe on Windows or run "./PocketBridge Studio.app/Contents/Resources/Compatibility/PocketBridge" in Terminal on Mac. The original CLI and optional driver bridge embed Python. Studio itself uses a Flutter UI and Rust listener. No separate Python installation is needed.

Test hardware separately before relying on these builds. Verify the virtual camera, stereo cable, input revocation, sleep and wake, actual USB tethering and conferencing software. Protect codes and do not share pairing screenshots.
