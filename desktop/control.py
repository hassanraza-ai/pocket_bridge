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

    def radio(self, ticket, action):
        if not self.sock or not ticket or not (action == "scan" or action.startswith("read:")):
            return
        try:
            self.sock.sendall(f"radios {ticket} {action}\n".encode("ascii"))
        except OSError:
            pass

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

    def forget_inputs(self):
        if self.sock:
            try:
                self.sock.sendall(b"forget-inputs\n")
            except OSError:
                pass

    def approve_input(self, kind, token, allow=True):
        if self.sock and kind in ("touch", "game", "tablet", "keys", "remote", "slides", "media") and token and len(token) == 24:
            try:
                verb = "allow-input" if allow else "deny-input"
                self.sock.sendall(f"{verb} {kind} {token}\n".encode("ascii"))
                return True
            except OSError:
                pass
        return False

    def parcel(self, ticket, action, value=""):
        if not self.sock or not ticket:
            return
        data = json.dumps(dict(ticket=ticket, action=action, value=value))
        try:
            self.sock.sendall(b"parcel " + data.encode("ascii") + b"\n")
        except OSError:
            pass

    def approve_screen(self, ticket, mode):
        if (self.sock and ticket and len(ticket) == 32
                and mode in ("wide", "compact", "portrait")):
            try:
                self.sock.sendall(f"allow-screen {ticket} {mode}\n".encode("ascii"))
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


class CallHealth:
    """Only use counters, arrival times and a peak. Never activate a device."""
    kinds = ("video", "audio")
    names = {"video": "Camera", "audio": "Microphone"}

    def __init__(self):
        self.started = self.last_signal = self.sample = None
        self.active = set()
        self.progress = {}
        self.slow = set()
        self.skipping = set()

    def update(self, event, problems=(None, None)):
        if event["phase"] != "live" or event.get("speaker"):
            self.__init__()
            return ""
        now, arrivals = event["at"], event["arrivals"]
        counts, drops = event["delivered"], event["drops"]
        if self.started is None or now < self.started:
            self.__init__()
            self.started = self.last_signal = now
        self.active.update(event["expected"])
        self.active.update(arrivals)
        if not self.active:
            return "No call devices streaming."
        if event["peak"] >= .005:
            self.last_signal = now
        for kind in self.active:
            count, last = self.progress.get(kind, (0, self.started))
            if counts[kind] != count:
                last = now
            self.progress[kind] = counts[kind], last
        if not self.sample:
            self.sample = now, counts.copy(), drops.copy()
        start, before, skipped = self.sample
        elapsed = now - start
        if elapsed >= 2:
            self.slow = {k for k, minimum in (("video", 27), ("audio", 46))
                         if (counts[k] - before[k]) / elapsed < minimum}
            self.skipping = {k for k in self.kinds if drops[k] - skipped[k] >= 3}
            self.sample = now, counts.copy(), drops.copy()
        issues = []
        for index, kind in enumerate(self.kinds):
            if kind not in self.active:
                continue
            name = self.names[kind]
            if not event["enabled"][index]:
                issues.append(problems[index] or f"{name} unavailable. Stop sharing and recheck devices.")
            elif kind in event["failed"]:
                issues.append(f"{name} output failed. Close other apps using it and reconnect.")
            elif kind not in arrivals:
                issues.append(f"Waiting for {name.lower()}…" if now - self.started < 4 else
                              f"No {name.lower()} data. Check Android permissions and keep the app open.")
            elif now - arrivals[kind] >= 2:
                issues.append(f"{name} stopped arriving. Check the phone and cable.")
            elif now - self.progress[kind][1] >= 2:
                issues.append(f"{name} output stalled on Linux. Stop and recheck devices.")
            elif not counts[kind] or now - self.started < 2:
                issues.append(f"Checking {name.lower()}…")
            elif kind in self.skipping:
                issues.append(f"{name} skipping data. Reduce PC load or use 480p.")
            elif kind in self.slow:
                issues.append("Below 27 fps. Try brighter light or 480p." if kind == "video" else
                              "Audio below 46 blocks/s. Check the link and PC load.")
            elif kind == "audio" and now - self.last_signal >= 5:
                issues.append("Very quiet mic. Speak and check the phone's mute setting.")
        if issues:
            return " ".join(issues)
        devices = " and ".join(self.names[k].lower() for k in self.kinds if k in self.active)
        return f"Linux is receiving {devices}. Check app permissions before your call."


def check_result(raw):
    """Only numerical results or known messages may reach the GTK window."""
    try:
        info = json.loads(raw)
        if info.get("error"):
            return {
                "missing": "Install optional Playwright and Chrome or Chromium. See DESKTOP.md.",
                "timeout": "Browser test timed out. Check the phone, then retry.",
                "capture": "Browser could not open both PocketBridge devices. Check permissions and close other calls.",
            }.get(info["error"], "Browser check unavailable.")
        fps, changed = float(info["browserFps"]), float(info["changedPreviewFps"])
        audio = "sound detected" if info["aboveMinus50dB"] else "very quiet, check mute"
        motion = " · no visible movement" if changed < 1 else ""
        return f"Browser sample · {fps:.1f} fps{motion} · {audio}. Each site needs its own permission."
    except (AttributeError, TypeError, KeyError, ValueError):
        return "Browser test interrupted. Close other calls and retry."
