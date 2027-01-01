"""User-session lifecycle for the Linux app. No shell, permanent listener or log files."""
import json
import os
from pathlib import Path
import queue
import socket
import subprocess
import threading

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HELPER = Path("/usr/lib/pocketbridge/ui/setup_devices.py")
LOADER = Path("/etc/systemd/system/multi-user.target.wants/pocketbridge-camera.service")
LAUNCHER = Path("/usr/bin/pocketbridge-desktop")
STARTUP = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart/pocketbridge-desktop.desktop"
ENTRY = """[Desktop Entry]
Type=Application
Name=PocketBridge
Exec=/usr/bin/pocketbridge-desktop
TryExec=/usr/bin/pocketbridge-desktop
Icon=pocketbridge
Terminal=false
"""
RESULT = {
    0: "Setup finished. Checking your devices…",
    10: "Setup requires an installed Debian or Ubuntu desktop package and administrator approval.",
    11: "Package installation failed. Check connectivity, package lists and headers for your kernel, then retry.",
    12: "Camera driver could not load. Check DKMS and Secure Boot signing, then retry after restarting Linux.",
    13: "Another loopback configuration is active. Existing cameras were left alone. See the Linux guide.",
    14: "A setup tool is unavailable. Check your distribution packages and retry.",
    15: "The camera startup setting failed. Check systemd, then try again.",
    126: "Setup cancelled. No approval was granted.",
    127: "Administrator approval unavailable. Check your desktop authentication agent.",
}


def startup(enabled, path=STARTUP):
    if enabled:
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("x", encoding="utf-8") as f:
            f.write(ENTRY)
    elif not path.is_symlink() and path.read_text(encoding="utf-8") == ENTRY:
        path.unlink()
    else:
        raise OSError("A different application owns this startup file.")


def setup(action):
    if action not in ("install", "install-boot", "disable-boot"):
        raise ValueError("Invalid setup option")
    if HERE != HELPER.parent or not HELPER.is_file() or HELPER.stat().st_uid:
        return 10
    try:
        return subprocess.run(["/usr/bin/pkexec", "--disable-internal-agent", str(HELPER), action],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode
    except OSError:
        return 127


class Receiver:
    def __init__(self, command, transport=("--tether",)):
        self.command = command
        self.transport = transport
        self.child = self.sock = None
        self.messages = queue.Queue(4)

    def start(self):
        if self.child is not None:
            raise RuntimeError("Receiver already started")
        parent, child = socket.socketpair()
        self.messages = queue.Queue(4)
        try:
            self.child = subprocess.Popen(
                [*self.command, *self.transport, "--system-devices", "--desktop-fd", str(child.fileno())],
                pass_fds=(child.fileno(),), stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            parent.close()
            raise
        finally:
            child.close()
        self.sock = parent
        threading.Thread(target=self.read, args=(parent, self.messages), daemon=True).start()

    @staticmethod
    def read(channel, messages):
        try:
            with channel.makefile("rb") as stream:
                while True:
                    line = stream.readline(800000)
                    if not line or not line.endswith(b"\n"):
                        break
                    event = json.loads(line)
                    if messages.full():
                        try:
                            messages.get_nowait()
                        except queue.Empty:
                            pass
                    messages.put_nowait(event)
        except (ValueError, OSError):
            pass
        finally:
            channel.close()

    def pairing(self, action, ticket=None):
        if not self.sock:
            return
        if action in ("manual", "scan"):
            command = "pair-" + action
        elif action in ("accept", "decline") and ticket and len(ticket) == 32:
            command = "pair-" + action + " " + ticket
        else:
            return
        try:
            self.sock.sendall((command + "\n").encode("ascii"))
        except OSError:
            pass

    def approve_input(self, kind, token):
        if self.sock and kind in ("touch", "game", "tablet", "keys", "remote") and token and len(token) == 24:
            try:
                self.sock.sendall(f"allow-input {kind} {token}\n".encode("ascii"))
            except OSError:
                pass

    def approve_speaker(self, token):
        if self.sock and token and len(token) == 32:
            try:
                self.sock.sendall(b"allow-speaker " + token.encode("ascii") + b"\n")
            except OSError:
                pass

    def disconnect(self):
        if self.sock:
            try:
                self.sock.sendall(b"stop\n")
            except OSError:
                pass

    def shutdown(self):
        if not self.child:
            return
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.child.wait(timeout=6)
        except subprocess.TimeoutExpired:
            self.child.terminate()
            try:
                self.child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.child.kill()
                self.child.wait()
        self.child = self.sock = None

    def protect(self):
        if self.child:
            raise RuntimeError("Stop the receiver before migrating a pairing")
        subprocess.run([*self.command, "--protect-tether"], check=True, timeout=45,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def forget(self):
        if self.child:
            raise RuntimeError("Stop the receiver before forgetting a device")
        subprocess.run([*self.command, "--forget-tether"], check=True, timeout=20,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Rates:
    def __init__(self):
        self.sample = None
        self.camera = self.mic = None

    def update(self, event):
        if event["phase"] != "live":
            self.__init__()
            return
        now = event["at"]
        current = event["delivered"]
        if self.sample is None:
            self.sample = now, current
        last, counts = self.sample
        elapsed = now - last
        if elapsed >= 1:
            self.camera, self.mic = (max(0, (current[k] - counts[k]) / elapsed) for k in ("video", "audio"))
            self.sample = now, current
