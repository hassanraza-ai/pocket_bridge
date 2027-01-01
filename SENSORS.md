# Phone readings on Linux

The Linux camera and microphone appear as system inputs. Motion, location, battery, light and proximity have separate consumers. A website still uses its own location permissions.

## Use the desktop

Pair with the [native Linux window](DESKTOP.md). Select the desired sensors in the foreground Android app, then tap **Start sharing**. Light and proximity appear only if Android reports a corresponding sensor. A phone may supply only one of the two motion sensors. Missing axes appear as dashes.

The native window shows the latest readings, measured motion rate and location uncertainty. It omits latitude and longitude. On a compatible receiver each selected sensor has its own stop button on the phone. Stopping motion leaves the microphone running. Re-enable stopped sensors in a new sharing session. **Stop sharing** clears the entire session. Older receivers support the original packets and may require stopping all sharing.

| Reading | Units and interpretation | Timing and expiry in GTK |
|---|---|---|
| Motion | Acceleration including gravity in m/s² along X, Y, Z. Rotation in degrees/s around Z, X, Y. The desktop remaps X/Y to the current screen using Android display rotation. Reported accuracy is an Android category, separate from rate. | Up to 50 updates/s requested. Axes missing for over 250 ms become unavailable when the companion sensor is running. Stale after 1 second. |
| Location | Latitude and longitude in degrees and horizontal accuracy in metres. Approximate mode rounds to 0.01° on Android and sets a minimum radius of 1,000 m. It can still reveal your area. | Android requests updates no faster than every 3 seconds. Fixes older than a minute are skipped. Stale after 20 seconds without an update. |
| Battery | Percentage and charging flag. | Every 15 seconds. Stale after 35 seconds. |
| Light and proximity | Lux and centimetres. Some proximity sensors report only near and far. | Requested at 5 Hz with a 10 Hz sender cap. Some devices report changes only. Stale after 12 seconds can mean no change. |

The receiver counts time since receipt using its own monotonic clock. The [Android sensor coordinate system](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview) is fixed to the phone's natural orientation. A reading without calibration is unsuitable for navigation or safety decisions.

## Use an offline local client

These examples use Python, Tk and the receiver dependencies. Quit the GTK app before starting the CLI receiver. The GTK app has no local web listener. Use only a trusted single-user computer. The CLI dashboard can show coordinates even when the optional API is disabled.

Choose **one** feed. Run the following in a private Bash terminal from the repository root. Substitute `LOCATION` and `location` for `MOTION` and `motion` to view position instead. Use a distinct random value for each feed. Run each command separately in an interactive Bash shell.

```bash
export POCKETBRIDGE_MOTION_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(32))')"
# Run in an interactive shell with job control.
python bridge.py --tether --open-dashboard &
# Pair and start sharing the matching sensor before continuing.
python examples/instruments.py motion
# After the viewer closes, bring the receiver back and stop it with Ctrl+C.
fg %+
unset POCKETBRIDGE_MOTION_TOKEN
```

The first valid sample sets the reference. Use **Set next reading as zero** to recalibrate. Tilt uses natural device axes and a gravity estimate. The position view plots east and north displacement in metres on a local plane with a circle for the sum of the two reported radii. It has no basemap, network map provider, file export or location history. It discards its reference when stale and exits on revocation. Disconnect the receiver when finished.

## Integration contract

- CLI only. Open a read-only WebSocket at `ws://127.0.0.1:8765/api/v1/motion` or `/api/v1/location`. Pass `Authorization: Bearer <token>` and no Origin header. Never put tokens in URLs, command arguments or logs. The environment variables are `POCKETBRIDGE_MOTION_TOKEN` and `POCKETBRIDGE_LOCATION_TOKEN`. Omit them to disable access. Restart the receiver to rotate them.
- Each text message contains one JSON field. Motion is `{"motion":[ms,ax,ay,az,rz,rx,ry]}` in natural axes. The time is phone monotonic milliseconds. Unavailable values are null. Location is `{"location":[latitude,longitude,accuracy]}`. The original location format carries no time. Record receipt time locally if needed. The location client receives the precision explicitly selected on the phone.
- Each feed permits up to eight clients. Slow readers keep one pending message. Revoking one feed closes that feed and rejects late samples without disabling the other. Receiver disconnect clears both. A client that copies a sample can retain it, so authorize only trusted software.
- The receiver advertises sensor extensions in the WebSocket upgrade header `X-PocketBridge-Sensors: 1`. Android type 10 carries `[kind,ms,value]`. Light and proximity are numeric. Orientation carries quarter turns and accelerometer and gyroscope accuracy codes. Null for a sensor kind revokes it. Types 3, 5 and 6 retain the [original format](README.md#protocol-and-limits).
