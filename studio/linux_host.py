"""Private desktop UI pipe. Pairing visuals stay local. Never log the payload."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import queue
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


class Controls:
    """Keep opaque grants in GTK. Bind each click to the exact displayed request."""
    base = ("retry", "network", "install", "protect", "forget", "background", "autostart",
            "clear_inputs", "stop", "call_button")
    live = ("allow_input", "decline_input", "extend", "grant")
    parcel = ("file_send", "text_send", "receive", "decline", "pause_transfer", "copy_received")
    radios = ("radio_scan", "radio_read")
    approvals = ("accept_pair", "decline_pair", "allow_input", "decline_input", "extend", "grant", "receive", "decline")

    def __init__(self):
        self.revision = 0
        self.identity = None

    def view(self, w):
        page = w.stack.get_visible_child_name()
        names = list(self.base)
        if w.phase == "pair":
            names.extend(("accept_pair", "decline_pair") if w.pair_ticket else ("switch_pair",))
        if w.phase in ("standby", "live"):
            names.extend(self.live)
        if page == "parcel":
            names.extend(self.parcel)
        if page == "radios":
            names.extend(self.radios)
        buttons = {}
        for name in names:
            button = getattr(w, name)
            if not button.get_visible() or not button.get_sensitive():
                continue
            label = button.get_label().replace("_", "")
            if name in ("autostart", "background"):
                label += " · " + ("On" if button.get_active() else "Off")
            buttons[name] = label
        options = {}
        for name in ("screen_size", "radio_list"):
            combo = getattr(w, name)
            if (name == "screen_size" and w.screen_ticket or name == "radio_list" and page == "radios") and combo.get_sensitive():
                options[name] = dict(values=[str(row[0])[:90] for row in combo.get_model()][:64],
                                     index=combo.get_active())
        identity = (w.phase, page, w.pair_ticket, w.permission, w.screen_ticket, w.speaker_ticket,
                    w.radio_ticket, (w.offer or {}).get("ticket"), (w.offer or {}).get("phase"),
                    w.receiver.child, w.input_kind, w.input_state, w.check, buttons, options)
        if self.identity != identity:
            self.identity = identity
            self.revision += 1
        return dict(revision=self.revision, buttons=buttons, options=options, page=page)

    def invoke(self, window, command):
        fields = command.split("/")
        if len(fields) != 3:
            return
        revision, key, index = fields
        view = self.view(window)
        if revision != str(view["revision"]):
            return
        if key in view["buttons"]:
            self.revision += 1
            getattr(window, key).clicked()
        elif key in view["options"] and index.isascii() and index.isdigit() and len(index) <= 2:
            if int(index) < len(view["options"][key]["values"]):
                self.revision += 1
                getattr(window, key).set_active(int(index))


def main():
    if os.geteuid() == 0 or not (UI / "panel.py").is_file():
        raise SystemExit("Install PocketBridge 0.5.2 Linux DEB. Launch Studio as the desktop user.")
    sys.path.insert(0, str(UI))
    import panel

    class Host(panel.Window):
        def __init__(self, app, receiver):
            self.photo = None
            self.latest = {"phase": "waiting"}
            self.sent = None
            self.ui = Controls()
            self.frames = queue.Queue(maxsize=1)
            super().__init__(app, receiver)
            self.child = subprocess.Popen([str(HERE / "pocketbridge")], stdin=subprocess.PIPE,
                                          stdout=subprocess.PIPE, bufsize=0)
            threading.Thread(target=self.write_frames, daemon=True).start()
            self.connect("destroy", lambda *_: self.child.terminate() if self.child.poll() is None else None)
            threading.Thread(target=self.listen, daemon=True).start()
            panel.GLib.timeout_add(200, self.send)

        def render(self, event):
            super().render(event)
            if event["phase"] != "live" or not self.preview.get_visible():
                self.photo = None
            elif event.get("jpeg"):
                self.photo = event["jpeg"]
            self.latest = {key: event[key] for key in ("phase", "peak", "expected", "at", "arrivals",
                                                        "failed", "drops") if key in event}

        def send(self):
            if self.closing or self.child.poll() is not None:
                return False
            data = json.loads(snapshot(self, self.latest))
            view = self.ui.view(self)
            data.update(view)
            data["pending"] |= any(key in view["buttons"] for key in self.ui.approvals)
            data["headline"] = self.title_text.get_text()[:100]
            data["health"] = self.health.get_text()[:360]
            if data["phase"] == "live":
                data["readings"] = self.sensors.get_text()[:2048]
                if self.photo and data["video"]["age"] < 2000:
                    data["preview"] = self.photo
            data["notice"] = self.notice.get_text()[:240]
            data["detail"] = self.detail.get_text()[:360]
            if self.phase == "pair":
                if self.pair_ticket:
                    data["compare"] = self.code.get_text()
                elif self.qr.get_visible() and self.last_qr:
                    data["qr"] = self.last_qr
                    data["manual"] = self.code.get_text()
            if view["page"] == "radios":
                data["extra"] = self.hotspot.get_text() + "\n" + self.radio_hint.get_text()
            if view["page"] == "parcel":
                data["transfer"] = self.transfer_label.get_text()[:256]
                data["progress"] = self.transfer_bar.get_fraction()
            if data != self.sent:
                if self.frames.full():
                    try:
                        self.frames.get_nowait()
                    except queue.Empty:
                        pass
                self.frames.put_nowait(json.dumps(data, separators=(",", ":")).encode() + b"\n")
                self.sent = data
            return True

        def write_frames(self):
            # A single writer owns the pipe. Only the most recent unsent state is kept.
            try:
                while True:
                    pending = memoryview(self.frames.get())
                    while pending:
                        pending = pending[os.write(self.child.stdin.fileno(), pending):]
            except (BrokenPipeError, OSError):
                return

        def listen(self):
            for line in self.child.stdout:
                if line.startswith(b"PB1:"):
                    panel.GLib.idle_add(self.command, line[4:].strip())
            panel.GLib.idle_add(self.command, b"show")

        def command(self, action):
            if self.closing:
                return False
            if action.startswith(b"ui/"):
                self.ui.invoke(self, action[3:].decode("ascii", "ignore"))
            elif action == b"synced":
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

    receiver = panel.Receiver
    panel.Receiver = lambda _command: receiver([str(HERE / "receiver/PocketBridge")])
    panel.Window = Host
    return panel.main()


if __name__ == "__main__":
    sys.exit(main())
