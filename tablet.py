"""Opt-in Linux absolute pen with contact, pressure and a bounded report rate."""
import asyncio
import struct
import sys
import time

from touchpad import InputGrant


class LinuxTablet:
    def __init__(self):
        if sys.platform != "linux":
            raise RuntimeError("Linux input required")
        from evdev import AbsInfo, UInput, ecodes as e
        self.e = e
        # Physical dimensions of the nominal 16:9 drawing surface in mm.
        x = AbsInfo(0, 0, 32767, 0, 0, 205)
        y = AbsInfo(0, 0, 32767, 0, 0, 364)
        pressure = AbsInfo(0, 0, 1023, 0, 0, 0)
        self.device = UInput({e.EV_ABS: [(e.ABS_X, x), (e.ABS_Y, y), (e.ABS_PRESSURE, pressure)],
                              e.EV_KEY: [e.BTN_TOOL_PEN, e.BTN_TOUCH]},
                             name="PocketBridge Pen")

    def apply(self, down, x, y, pressure):
        e, out = self.e, self.device
        out.write(e.EV_KEY, e.BTN_TOUCH, down)
        out.write(e.EV_KEY, e.BTN_TOOL_PEN, down)
        out.write(e.EV_ABS, e.ABS_X, x)
        out.write(e.EV_ABS, e.ABS_Y, y)
        out.write(e.EV_ABS, e.ABS_PRESSURE, pressure)
        out.syn()

    def close(self):
        self.device.close()


class Tablet(InputGrant):
    def reset(self):
        super().reset()
        self.position = (0, 0)
        self.deadline = None
        self.start = self.count = 0

    def dispatch(self, packet, expired):
        if self.backend is None or len(packet) != 8:
            raise ValueError("No approved pen or invalid packet")
        kind, down, x, y, pressure = struct.unpack("!BBHHH", packet)
        if (kind != 9 or down > 1 or max(x, y) > 32767 or pressure > 1023
                or (not down and pressure)):
            raise ValueError("Invalid pen coordinates or pressure")
        now = time.monotonic()
        if now - self.start >= 1:
            self.start, self.count = now, 0
        self.count += 1
        if self.count > 150:
            raise ValueError("Too many pen reports")
        self.position = (x, y)
        self.backend.apply(down, x, y, pressure)
        if self.deadline:
            self.deadline.cancel()
        self.deadline = asyncio.get_running_loop().call_later(.5, expired)

    def revoke(self):
        if self.deadline:
            self.deadline.cancel()
            self.deadline = None
        try:
            if self.backend is not None:
                self.backend.apply(0, *self.position, 0)
        except Exception:
            print("Pen release failed. Disconnecting the device.", file=sys.stderr)
        finally:
            super().revoke()
