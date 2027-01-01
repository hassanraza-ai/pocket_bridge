# Development status

## Implemented in the developer preview

- Separate phone TLS listener and loopback dashboard, exact host and origin checks, rotating single-use credential and one active sender.
- Browser camera, PCM audio worklet, motion events, stop controls and local preview.
- Optional pyvirtualcam output and Linux Pulse-compatible source, plus stereo virtual cable output. All need physical validation.

## Evidence

Eight Python unittest cases passed in a Linux cloud session using Python 3.12, aiohttp 3.14.5 and Pillow 13.0.0. Tests used local WebSockets with synthetic JPEG, PCM and JSON payloads and mocked outputs. The test runner loaded files in memory in the read-only workspace. Node syntax checks passed for all three scripts. Browser launch was blocked locally by the read-only temporary directory. A separate smoke test exercises both pages with fake Chromium devices.

## Remaining release gates

1. Verify browser integration and clean installs on Linux, Windows and macOS.
2. On Android and Linux test pairing over USB with simultaneous downloads, stop/reconnect and real camera and microphone selection in OBS and a browser call. Record versions, actual motion availability, throughput, latency, losses and power usage. No physical tests completed yet.
3. Validate iOS Safari, Windows and macOS backends individually, including certificate and network restrictions. Confirm virtual cable routing on real systems.
4. Profile shared transport under load, add congestion handling and A/V sync. Review permissions and threat model before general release.

The [roadmap](ROADMAP.md) defines the MVP and later native clients.
