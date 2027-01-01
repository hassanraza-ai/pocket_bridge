# Source setup, maintenance and rollback

Use the [quick start](README.md#try-the-preview) for the first connection and review [trust and permissions](SECURITY.md). Python 3.12 is the reference runtime. Use one checkout and one virtual environment per revision. No system service, driver installer or startup entry is needed.

## Before changing versions

1. Stop sharing on both devices. Exit the receiver with Ctrl+C. Check the microphone, camera and optional controllers have disappeared from other applications.
2. Record the working commit, Python version, selected optional adapters and driver versions. Keep local changes separate. Use `python -m pip freeze` inside the existing environment for a private dependency record. Inspect it for local paths before sharing.
3. Keep TLS keys and any CA outside the repository, readable only by the appropriate user. The receiver has no application database to migrate. Keep the previous source and virtual environment available for rollback.

## Upgrade from source

Place the new reviewed revision in a separate directory. Open a terminal in that directory. Create a fresh environment without replacing the working one.

**Linux and macOS**

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -m unittest -v
.venv/bin/python bridge.py --help
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe bridge.py --help
```

Use the new environment's Python for all following steps. Install only the optional Python dependencies you already use. Recheck device names and cable IDs. Run your normal command with `--check` first. A temporary identity created during a check is discarded. Scan the new QR only after starting the actual receiver. Open a fresh dashboard and reload the phone page, then reconnect using a fresh pairing code. Verify preview before enabling devices one by one. Check native clients against the matching source revision.

## Troubleshooting

| Symptom | Check |
|---|---|
| Bind fails | Confirm the IP is on the PC, the interface is active and only one receiver holds the ports. Tether addresses can change after reconnect. |
| Certificate or QR rejected | Check the current dashboard, IP subject alternative name, clock and expiration. Rescan after a receiver restart. Only browser mode requires an already trusted certificate. |
| Phone cannot reach the PC | Check the selected network profile, local network permission, firewall scope and tether isolation. Try a trusted Wi-Fi network as a separate test. |
| Pairing fails | Close old sessions, check for another phone and use the current 16-character code. Wait for pending attempts to expire. |
| Preview works but no device | Verify the matching receiver flag, host backend and driver permissions. Check for competing apps. Try a single output, then restart after fixing errors. |
| Stutter or heat | Select Data saver in browser mode. Check PC adapter warnings and restart without optional adapters to isolate the issue. |
| No PC sound on phone | Try a supported tab with audio selected in the PC chooser, then enable sound on the phone. Check local UDP reachability. |

## Rollback and removal

For rollback stop the new receiver, run the previous checkout with its original environment, refresh both browser pages and pair anew. If a dependency caused the regression, retain the failing revision and sanitized error for investigation. Avoid downgrading to a known vulnerable dependency.

For removal stop the app and exit the receiver. Remove only the project-specific virtual environment and checkout once local work is saved. Remove any dedicated firewall exception, test CA trust and unused certificate files. Clear pairing data from your clipboard. Revoke browser and OS permissions. Remove separately installed drivers using their own documented method only if no other application relies on them. Check that ports 8443 and 8765 are no longer held by PocketBridge. Verify ordinary tethered internet still works.

## Distribution boundary

The approved [v0.1.0-alpha packages](docs/README.md) cover Android, Windows and Linux. The APK uses a disposable test key. Windows binaries lack Authenticode signatures. Future releases need a stable signing identity. Before a production release, use a reviewed revision and clean runners. Pin dependencies for each OS and architecture, inventory third-party licenses and keep signing credentials outside the repository. Test installation, update, uninstall and rollback on fresh systems. Preserve external driver consent. Record checksums and signed artifact provenance before publishing links. Public compatibility statements require the corresponding [hardware record](HARDWARE.md).
