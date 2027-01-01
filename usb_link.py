"""A single, explicitly selected ADB reverse tunnel. No network discovery."""
import asyncio
import os
import shutil
import subprocess
import sys

PORT = "tcp:8443"


class CableError(RuntimeError):
    pass


class Cable:
    def __init__(self, emulator=False):
        self.adb = shutil.which("adb")
        self.selector = ["-e" if emulator else "-d"]
        self.owned = False

    def command(self, *args):
        if not self.adb:
            raise CableError("Install Android Platform Tools (adb) on this computer, then restart.")
        env = os.environ.copy()
        if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
            env.pop("LD_LIBRARY_PATH", None)
            if env.get("LD_LIBRARY_PATH_ORIG"):
                env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
        try:
            result = subprocess.run([self.adb, *self.selector, *args], capture_output=True,
                                    text=True, timeout=8, env=env)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CableError("ADB did not respond. Check the USB cable and restart PocketBridge.") from exc
        if result.returncode:
            error = result.stderr.lower()
            if "unauthorized" in error:
                raise CableError("Unlock Android and allow USB debugging for this trusted PC, then retry.")
            if "more than one" in error:
                raise CableError("Connect just one Android device by USB and retry.")
            if "no permissions" in error:
                raise CableError("Check Linux USB device permissions and Android udev rules. Run as a normal user.")
            if "cannot rebind" in error or "already" in error or "address in use" in error:
                raise CableError("Android port 8443 is busy. Close the other session. Existing tunnels were preserved.")
            raise CableError("No ready USB link. Check the data cable, USB debugging and authorization with adb devices.")
        return result.stdout.strip()

    def select(self):
        serial = self.command("get-serialno")
        if not serial or serial == "unknown" or any(c.isspace() for c in serial):
            raise CableError("No single authorized Android device was found.")
        self.selector = ["-s", serial]
        if self.command("get-state") != "device":
            raise CableError("USB device offline. Unlock it and reconnect the cable.")

    def mapped(self):
        return any(line.split()[-2:] == [PORT, PORT]
                   for line in self.command("reverse", "--list").splitlines())

    def open(self):
        self.select()
        self.command("reverse", "--no-rebind", PORT, PORT)
        self.owned = True
        if not self.mapped():
            raise CableError("The phone did not confirm a USB tunnel. Update Android Platform Tools.")

    async def monitor(self):
        while True:
            await asyncio.sleep(3)
            if not await asyncio.to_thread(self.mapped):
                raise CableError("USB disconnected. Connect the cable and restart PocketBridge to pair again.")

    def close(self):
        if self.owned:
            self.owned = False
            try:
                if self.mapped():
                    self.command("reverse", "--remove", PORT)
            except CableError:
                print("USB unavailable during cleanup. Check adb reverse --list after reconnecting.", file=sys.stderr)
