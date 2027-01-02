"""Create one desktop bundle on its target platform, without OS drivers."""
from importlib import metadata
from pathlib import Path
import subprocess
import sys

windows = sys.platform == "win32"
out = Path("work")
out.mkdir(exist_ok=True)
notices = out / "THIRD-PARTY.txt"
with notices.open("w", encoding="utf-8") as stream:
    print("PocketBridge 0.5.0-alpha | Desktop build environment", file=stream)
    print("This inventory includes build tools and optional components.", file=stream)
    for dist in sorted(metadata.distributions(), key=lambda d: d.name.lower()):
        print("\n", dist.name, dist.version, file=stream)
        print(dist.metadata.get("License-Expression") or dist.metadata.get("License", ""), file=stream)
        for path in dist.files or []:
            if ".dist-info/" in str(path) and ("licenses/" in str(path) or
                    path.name.lower().startswith(("license", "notice", "copying"))):
                print(path.locate().read_text(encoding="utf-8", errors="replace"), file=stream)

cmd = [
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
    "--onefile" if windows else "--onedir", "--name", "PocketBridge",
    "--paths", ".", "--add-data", "web:web",
    "--add-data", str(notices) + ":.", "--add-data", "SECURITY.md:.",
    "--collect-all", "pyvirtualcam", "--collect-submodules", "aiohttp",
    "--hidden-import", "PIL.JpegImagePlugin", "--hidden-import", "PIL.PngImagePlugin",
    "--hidden-import", "qrcode.image.pil", "--hidden-import", "psutil",
]
if windows:
    cmd.extend(["--collect-all", "_sounddevice_data", "--hidden-import", "pynput.mouse._win32",
                "--hidden-import", "pynput.keyboard._win32"])
elif sys.platform == "darwin":
    cmd.extend(["--collect-all", "_sounddevice_data", "--hidden-import", "pynput.mouse._darwin",
                "--hidden-import", "pynput.keyboard._darwin"])
else:
    cmd.extend(["--hidden-import", "pynput.mouse._xorg", "--hidden-import", "pynput.keyboard._xorg",
                "--hidden-import", "evdev"])
subprocess.run(cmd + ["distribution/receiver.py"], check=True)
