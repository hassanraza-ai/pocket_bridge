"""Package the actual tested release binaries and their driver compatibility adapter."""
from pathlib import Path
import os
import socket
import time
import errno
import platform
import shutil
import subprocess
import sys
import json

root = Path.cwd()
app = Path(os.environ["APP"])
windows = sys.platform == "win32"
dist = root / "packages"
dist.mkdir(exist_ok=True)
bundle = root / "work/bundle"
target = root / "workstation/target/release"
core = root / "studio/core/target/release"
exe = ".exe" if windows else ""
if windows:
    shutil.copytree(app / "build/windows/x64/runner/Release", bundle)
    folder = bundle
    launch = folder / "pocketbridge.exe"
    library = "pocket_core.dll"
    (folder / "Compatibility").mkdir()
    shutil.copy2("dist/PocketBridge.exe", folder / "Compatibility/PocketBridge.exe")
else:
    package, = (app / "build/macos/Build/Products/Release").glob("*.app")
    bundle.mkdir()
    mac = bundle / package.name
    shutil.copytree(package, mac, symlinks=True)
    folder = mac / "Contents/MacOS"
    launch = folder / package.stem
    library = "libpocket_core.dylib"
    shutil.copytree("dist/PocketBridge", mac / "Contents/Resources/Compatibility", symlinks=True)
host = folder / ("studio-host" + exe)
compat = (folder if windows else mac / "Contents/Resources") / "Compatibility" / ("PocketBridge" + exe)
shutil.copy2(target / host.name, host)
shutil.copy2(core / library, folder / library)
for path in ["SECURITY.md", "work/THIRD-PARTY.txt", "workstation/TESTING.md"]:
    shutil.copy2(path, bundle)
if not windows:
    # Local development signature only. No Apple Developer identity or notarization.
    architectures = subprocess.check_output(["lipo", "-archs", launch], text=True).split()
    if len(architectures) > 1:
        subprocess.run(["lipo", launch, "-thin", platform.machine(), "-output", launch], check=True)
    for binary in [host, folder / library]:
        subprocess.run(["codesign", "--force", "--sign", "-", binary], check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", mac], check=True)
    subprocess.run(["codesign", "--verify", mac], check=True)
    print("Mac development signature verified", flush=True)
    for binary in [launch, host, compat, folder / library]:
        subprocess.run(["lipo", binary, "-verify_arch", platform.machine()], check=True)
print("Testing packaged applications", flush=True)
assert launch.is_file()
env = dict(os.environ, PYTHONPATH=str(root))
subprocess.run([sys.executable, "workstation/qa.py", host], check=True, timeout=100)
# The compatibility self-check intentionally does not enable SO_REUSEADDR.
# Wait for sockets from the preceding Rust replay to leave TIME_WAIT on macOS.
if not windows:
    deadline = time.monotonic() + 150
    while True:
        try:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 8443))
            break
        except OSError as error:
            if error.errno != errno.EADDRINUSE or time.monotonic() >= deadline:
                raise
            time.sleep(2)
subprocess.run([sys.executable, "distribution/check_bundle.py", compat], check=True, env=env, timeout=180)
inventory = json.loads(subprocess.check_output([compat, "--studio-inventory"], timeout=60))
assert len(inventory) == 2 and all(isinstance(a, list) for a in inventory)
if windows:
    subprocess.run([compat, "--list-devices"], check=True, timeout=60)
subprocess.run([launch, "--smoke"], check=True, timeout=75, env=dict(os.environ, POCKETBRIDGE_SMOKE="1"))
print("Packaged Flutter dashboard and Rust host completed the startup handshake", flush=True)
if windows:
    shutil.make_archive(str(dist / "PocketBridge-0.8.0-windows-x64-portable"), "zip", bundle)
    shutil.copy2(compat, dist / "PocketBridge-Compatibility-windows-x64.exe")
else:
    archive = dist / f"PocketBridge-0.8.0-macos-{platform.machine()}.tar.gz"
    subprocess.run(["tar", "-C", bundle, "-czf", archive, "."], check=True,
                   env=dict(os.environ, COPYFILE_DISABLE="1"))
    with (bundle.parent/"test-extract.txt").open("w") as log:
        subprocess.run(["tar", "-tzf", archive], stdout=log, check=True)
