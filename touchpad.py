"""Explicitly enabled, per-connection pointer control. Drag holds require short renewable leases."""
import asyncio
import os
import secrets
import struct
import sys
import time


class Pointer:
    """Desktop mouse backend. Import optional packages only when explicitly requested."""

    def __init__(self):
        if sys.platform.startswith("linux") and os.environ.get("XDG_SESSION_TYPE") == "wayland":
            raise RuntimeError("Touchpad on Wayland needs --touchpad uinput and access to /dev/uinput.")
        from pynput.mouse import Button, Controller
        self.mouse = Controller()
        self.buttons = [Button.left, Button.right]

    def apply(self, action, x, y):
        if action == 0:
            self.mouse.move(x, y)
        elif action == 1:
            self.mouse.scroll(0, y)
        elif action in (4, 5):
            (self.mouse.press if action == 4 else self.mouse.release)(self.buttons[0])
        else:
            self.mouse.click(self.buttons[action - 2])

    def close(self):
        pass


class LinuxPointer:
    def __init__(self):
        if not sys.platform.startswith("linux"):
            raise RuntimeError("uinput is Linux-only")
        from evdev import UInput, ecodes as e
        self.e = e
        self.device = UInput({e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL],
                              e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT]}, name="PocketBridge Touchpad")

    def apply(self, action, x, y):
        e, d = self.e, self.device
        if action == 0:
            d.write(e.EV_REL, e.REL_X, x)
            d.write(e.EV_REL, e.REL_Y, y)
        elif action == 1:
            d.write(e.EV_REL, e.REL_WHEEL, y)
        elif action in (4, 5):
            d.write(e.EV_KEY, e.BTN_LEFT, int(action == 4))
            d.syn()
        else:
            key = e.BTN_LEFT if action == 2 else e.BTN_RIGHT
            try:
                d.write(e.EV_KEY, key, 1)
                d.syn()
            finally:
                d.write(e.EV_KEY, key, 0)
        d.syn()

    def close(self):
        self.device.close()


class InputGrant:
    """A single input device granted by one dashboard for one pairing."""

    def __init__(self, factory=None):
        self.factory = factory
        self.reset()

    def reset(self):
        self.backend = None
        self.owner = None
        self.nonce = None
        self.requested = False

    def request(self):
        if not self.factory or self.requested:
            return False
        self.requested = True
        self.nonce = secrets.token_hex(12)
        return True

    def status(self):
        if self.owner is not None:
            return "active"
        return self.nonce

    def approve(self, viewer, nonce):
        if self.nonce is None or nonce != self.nonce:
            return False
        self.nonce = None
        self.backend = self.factory()
        self.owner = viewer
        return True

    def revoke(self):
        previous = self.backend
        self.backend = self.owner = self.nonce = None
        if previous is not None and hasattr(previous, "close"):
            try:
                previous.close()
            except Exception as exc:
                print("Input device cleanup failed:", exc, file=sys.stderr)


class Touchpad(InputGrant):
    def reset(self):
        super().reset()
        self.last_move = self.last_button = float("-inf")
        self.allow_drag = False
        self.drag_timer = None
        self.dragging = False

    def release(self):
        if self.drag_timer:
            self.drag_timer.cancel()
            self.drag_timer = None
        if self.dragging:
            self.dragging = False
            self.backend.apply(5, 0, 0)

    def revoke(self):
        try:
            self.release()
        except Exception:
            print("Pointer release failed", file=sys.stderr)
        finally:
            super().revoke()

    def dispatch(self, packet):
        if self.backend is None or len(packet) != 4:
            raise ValueError("Touchpad unavailable or malformed event")
        kind, action, x, y = struct.unpack("!BBbb", packet)
        if kind != 4 or not (
                (action == 0 and abs(x) <= 80 and abs(y) <= 80)
                or (action == 1 and x == 0 and abs(y) == 1)
                or (action in (2, 3) and x == y == 0)
                or (self.allow_drag and action in (4, 5, 6) and x == y == 0)):
            raise ValueError("Invalid pointer action")
        now = time.monotonic()
        if action == 5:
            self.release()
            return
        if action in (4, 6):
            if action == 4 and not self.dragging:
                if now - self.last_button < .08:
                    return
                self.last_button = now
                self.dragging = True
                self.backend.apply(4, 0, 0)
            if self.dragging:
                if self.drag_timer:
                    self.drag_timer.cancel()
                self.drag_timer = asyncio.get_running_loop().call_later(.5, self.release)
            return
        if self.dragging and action != 0:
            return
        if action == 0:
            if now - self.last_move < .008:
                return
            self.last_move = now
        else:
            if now - self.last_button < .08:
                return
            self.last_button = now
        self.backend.apply(action, x, y)
