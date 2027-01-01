"""Bounded phone radio reports for the native desktop, never the web dashboard."""
import re
import secrets


class Radios:
    def __init__(self):
        self.ticket = secrets.token_hex(16)
        self.hotspot = "unknown"
        self.reporting = None
        self.state = "ready"
        self.devices = {}
        self.selection = None
        self.battery = None

    def command(self, ticket, action):
        if self.ticket != ticket or self.state in ("confirm", "scanning", "reading", "unsupported"):
            return None
        if action == "scan":
            self.devices.clear()
            self.selection = None
        elif action.startswith("read:") and action[5:] in self.devices:
            self.selection = action[5:]
        else:
            return None
        self.battery = None
        self.state = "confirm"
        return "radios:" + action

    def receive(self, message):
        if len(message) > 96 or not message.startswith("radios:"):
            return False
        data = message[7:]
        if data in ("report:legacy", "report:unavailable", "report:listening") and self.reporting is None:
            self.reporting = data[7:]
        elif data in ("hotspot:on", "hotspot:off", "hotspot:unknown"):
            self.hotspot = data[8:]
        elif data in ("denied", "unavailable", "unsupported", "expired", "off", "failed", "missing"):
            self.state = data
        elif data == "scanning" and self.state == "confirm" and self.selection is None:
            self.state = data
        elif data == "done" and self.state == "scanning":
            self.state = data
        elif data == "reading" and self.state == "confirm" and self.selection:
            self.state = data
        elif data.startswith("device:") and self.state == "scanning" and len(self.devices) < 8:
            match = re.fullmatch(r"device:([a-f0-9]{16}):([A-Za-z0-9 ._()-]{1,32})", data)
            if not match or match[1] in self.devices:
                return False
            self.devices[match[1]] = match[2]
        elif data.startswith("battery:") and self.state == "reading" and self.selection:
            if not re.fullmatch(r"battery:(?:[0-9]{1,2}|100)", data):
                return False
            self.battery = int(data[8:])
            self.state = "battery"
        else:
            return False
        return True

    def report(self):
        return dict(ticket=self.ticket, hotspot=self.hotspot, reporting=self.reporting, state=self.state,
                    devices=self.devices.copy(), selection=self.selection, battery=self.battery)
