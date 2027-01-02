"""Stage the shared Flutter UI in a disposable Windows or macOS runner."""
import pathlib
import shutil
import sys

root = pathlib.Path(__file__).resolve().parent.parent
out = pathlib.Path(sys.argv[1]).resolve()
if not (out / ".metadata").is_file() or out == root or root in out.parents:
    raise RuntimeError("Use a new Flutter application outside the repository")
windows = sys.platform == "win32"
studio = root / "studio"
for name in ("test", "lib"):
    shutil.rmtree(out / name, ignore_errors=True)
(out / "analysis_options.yaml").unlink(missing_ok=True)
(out / "lib").mkdir()
(out / "test").mkdir()
shutil.copy(root / "workstation/main.dart", out / "lib")
shutil.copy(root / "workstation/ui_test.dart", out / "test")
for name in ("style", "core", "dashboard", "receiver"):
    shutil.copy(studio / f"lib/{name}.dart", out / "lib")
shutil.copy(studio / "pubspec.yaml", out)


def patch(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise RuntimeError(f"Expected one anchor in {path}: {old}")
    path.write_text(text.replace(old, new), encoding="utf-8")


patch(out / "pubspec.yaml", "0.7.0+7", "0.8.0+8")
patch(out / "lib/core.dart", "/lib/libpocket_core.so", "/pocket_core.dll" if windows else "/libpocket_core.dylib")
patch(out / "lib/dashboard.dart", "data['lan'] == true ? 'LOCAL NETWORK' : 'USB TETHERING'",
      "Platform.isWindows ? 'WINDOWS  /  LOCAL' : 'MAC  /  LOCAL'")
patch(out / "lib/dashboard.dart", "import 'dart:convert';", "import 'dart:convert';\\nimport 'dart:io';".replace("\\n", "\n"))
patch(out / "lib/dashboard.dart", "Plug in a USB cable and enable USB tethering on Android. Your internet connection can stay on.",
      "Choose a private interface below. Keep internet access over USB tethering or use trusted Wi-Fi.")
patch(out / "lib/receiver.dart", "Close to minimize. Quit ends the connection.",
      "Closing Studio ends the session. For browser clients or direct ADB mode, use the bundled Compatibility receiver.")
patch(out / "lib/receiver.dart", "ExpansionTile(tilePadding:", "if (settings.any(buttons.containsKey)) ExpansionTile(tilePadding:")
patch(out / "lib/receiver.dart", "key == 'screen_size' ? 'Display size' : 'Bluetooth accessory'",
      "key == 'camera' ? 'Virtual camera' : key == 'audio' ? 'Audio cable' : 'Bluetooth accessory'")
if windows:
    patch(out / "windows/runner/main.cpp", 'L"pocketbridge"', 'L"PocketBridge Studio"')
else:
    patch(out / "macos/Runner/Configs/AppInfo.xcconfig", "PRODUCT_NAME = pocketbridge", "PRODUCT_NAME = PocketBridge Studio")
    for path in (out / "macos/Runner").glob("*.entitlements"):
        import plistlib
        data = plistlib.loads(path.read_bytes())
        data["com.apple.security.app-sandbox"] = False
        path.write_bytes(plistlib.dumps(data))
    patch(out / "macos/Runner/Info.plist", "</dict>\n</plist>",
          "<key>NSLocalNetworkUsageDescription</key><string>Connect a paired phone to the selected private network.</string>\n</dict>\n</plist>")
# Stage the optional compatibility CLI without changing the original entry point.
entry = (root / "distribution/receiver.py").read_text()
entry = entry.replace("    multiprocessing.freeze_support()", """    multiprocessing.freeze_support()
    if sys.argv[1:2] in (["--studio-camera"], ["--studio-audio"], ["--studio-inventory"]):
        from workstation.driver import run
        run()
        raise SystemExit(0)""")
(root / "work/receiver.py").write_text(entry)
freeze = (root / "distribution/freeze.py").read_text()
(root / "work/freeze.py").write_text(freeze.replace("distribution/receiver.py", "work/receiver.py"))
