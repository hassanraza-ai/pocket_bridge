"""Opt-in virtual gamepad. Four face buttons, shoulders, triggers and one stick."""
import asyncio
import struct
import sys
import time

from touchpad import InputGrant


class LinuxGamepad:
    def __init__(self):
        if not sys.platform.startswith("linux"):
            raise RuntimeError("Gamepad uinput requires Linux")
        from evdev import AbsInfo, UInput, ecodes as e
        self.e = e
        self.keys = [e.BTN_SOUTH, e.BTN_EAST, e.BTN_WEST, e.BTN_NORTH,
                     e.BTN_TL, e.BTN_TR, e.BTN_TL2, e.BTN_TR2]
        limits = AbsInfo(0, -127, 127, 0, 4, 0)
        self.device = UInput({e.EV_KEY: self.keys,
                              e.EV_ABS: [(e.ABS_X, limits), (e.ABS_Y, limits)]},
                             name="PocketBridge Gamepad")

    def apply(self, buttons, x, y):
        e = self.e
        for i, key in enumerate(self.keys):
            self.device.write(e.EV_KEY, key, (buttons >> i) & 1)
        self.device.write(e.EV_ABS, e.ABS_X, x)
        self.device.write(e.EV_ABS, e.ABS_Y, y)
        self.device.syn()

    def close(self):
        self.device.close()


class WindowsGamepad:
    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("Xbox adapter requires Windows")
        import vgamepad as vg
        self.keys = [getattr(vg.XUSB_BUTTON, "XUSB_GAMEPAD_" + name)
                     for name in ("A", "B", "X", "Y", "LEFT_SHOULDER", "RIGHT_SHOULDER")]
        self.device = vg.VX360Gamepad()

    def apply(self, buttons, x, y):
        d = self.device
        d.reset()
        for i, key in enumerate(self.keys):
            if buttons & (1 << i):
                d.press_button(button=key)
        d.left_trigger(value=255 if buttons & 64 else 0)
        d.right_trigger(value=255 if buttons & 128 else 0)
        d.left_joystick_float(x_value_float=x / 127, y_value_float=-y / 127)
        d.update()

    def close(self):
        self.device = None


class Gamepad(InputGrant):
    def reset(self):
        super().reset()
        self.start = self.count = 0
        self.deadline = None

    def dispatch(self, packet, expired):
        if self.backend is None or len(packet) != 4:
            raise ValueError("Gamepad unavailable or malformed report")
        kind, buttons, x, y = struct.unpack("!BBbb", packet)
        if kind != 7 or x == -128 or y == -128:
            raise ValueError("Invalid gamepad report")
        now = time.monotonic()
        if now - self.start >= 1:
            self.start, self.count = now, 0
        self.count += 1
        if self.count > 150:
            raise ValueError("Too many gamepad reports")
        self.backend.apply(buttons, x, y)
        if self.deadline:
            self.deadline.cancel()
        self.deadline = asyncio.get_running_loop().call_later(.5, expired)

    def revoke(self):
        if self.deadline:
            self.deadline.cancel()
            self.deadline = None
        try:
            if self.backend is not None:
                self.backend.apply(0, 0, 0)
        except Exception:
            print("Gamepad reset failed. Disconnecting the device.", file=sys.stderr)
        finally:
            super().revoke()
