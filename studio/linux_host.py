"""Run the installed receiver once. Mirror only coarse, non-identifying telemetry."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
UI = Path("/usr/lib/pocketbridge/ui")
INPUTS = {"touch": "Touchpad", "keys": "Keyboard", "remote": "Mouse & keyboard", "tablet": "Drawing tablet",
          "game": "Gamepad", "slides": "Slide remote", "media": "Media remote"}


def snapshot(window, event):
    phase = event["phase"]
    if phase == "live" and time.monotonic() - window.last_report > 3:
        phase = "stale"
    live = phase == "live"
    result = dict(phase=phase, lan=bool(window.local_link),
                  pending=bool(window.pair_ticket or window.screen_ticket or window.speaker_ticket
                               or window.input_state == "pending" or (window.offer and window.offer.get("phase") == "review")),
                  testing=bool(window.check),
                  test=bool(live and window.check_ready and window.call_button.get_sensitive()),
                  disconnect=window.stop.get_visible() and window.stop.get_sensitive(),
                  input=INPUTS.get(window.input_kind) if live else None,
                  level=round(min(1, max(0, event.get("peak", 0))) ** .5, 2) if live else 0)
    for key, rate in (("video", window.rates.camera), ("audio", window.rates.mic)):
        arrival = event.get("arrivals", {}).get(key)
        failed = live and key in event.get("failed", [])
        enabled = live and (failed or key in event.get("expected", []) or arrival is not None)
        result[key] = dict(on=int(enabled), failed=int(failed),
                           age=0xffffffff if arrival is None else min(2000, max(0, int(1000 * (event["at"] - arrival)))),
                           rate=round(rate, 1) if enabled and rate is not None else None,
                           drops=event["drops"][key] if enabled else 0)
    return json.dumps(result, separators=(",", ":")).encode() + b"\n"


def main():
    if os.geteuid() == 0 or not (UI / "panel.py").is_file():
        raise SystemExit("Install PocketBridge 0.5.2 Linux DEB. Launch Studio as the desktop user.")
    sys.path.insert(0, str(UI))
    import panel

    class Host(panel.Window):
        def __init__(self, app, receiver):
            self.latest = {"phase": "waiting"}
            self.sent = None
            super().__init__(app, receiver)
            self.child = subprocess.Popen([str(HERE / "pocketbridge")], stdin=subprocess.PIPE,
                                          stdout=subprocess.PIPE, bufsize=0)
            os.set_blocking(self.child.stdin.fileno(), False)
            self.connect("destroy", lambda *_: self.child.stdin.close())
            threading.Thread(target=self.listen, daemon=True).start()
            panel.GLib.timeout_add(200, self.send)

        def render(self, event):
            super().render(event)
            self.latest = {key: event[key] for key in ("phase", "peak", "expected", "at", "arrivals",
                                                        "failed", "drops") if key in event}

        def send(self):
            if self.closing or self.child.poll() is not None:
                return False
            data = snapshot(self, self.latest)
            if self.sent != data and len(data) <= 4096:
                try:
                    os.write(self.child.stdin.fileno(), data)
                    self.sent = data
                except BlockingIOError:
                    pass
                except BrokenPipeError:
                    return False
            return True

        def listen(self):
            for line in self.child.stdout:
                if line.startswith(b"PB1:"):
                    panel.GLib.idle_add(self.command, line[4:].strip())
            panel.GLib.idle_add(self.command, b"show")

        def command(self, action):
            if self.closing:
                return False
            if action == b"synced":
                print("Studio telemetry received", flush=True)
            elif action == b"ready":
                self.iconify()
                print("Studio dashboard ready", flush=True)
            elif action == b"disconnect" and self.stop.get_visible() and self.stop.get_sensitive():
                self.receiver.disconnect()
            elif action in (b"show", b"call", b"setup"):
                self.present()
                target = {b"call": self.call_button, b"setup": self.install}.get(action)
                if target and target.get_sensitive() and target.get_visible():
                    target.clicked()
            return False

    panel.Window = Host
    return panel.main()


if __name__ == "__main__":
    sys.exit(main())
