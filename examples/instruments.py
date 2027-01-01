"""Offline local sensor viewer. Run with motion or location as the only argument."""
import asyncio
import json
import math
import os
import sys
import time

from aiohttp import ClientSession, ClientError, WSMsgType


def offset(kind, sample, reference):
    if kind == "motion":
        x, y, z = sample[1:4]
        if None in (x, y, z):
            return None
        # Tilt relative to the baseline, in the device's natural orientation.
        def angles(vec):
            a, b, c = vec[1:4]
            return math.degrees(math.atan2(a, math.hypot(b, c))), math.degrees(math.atan2(b, math.hypot(a, c)))
        return tuple(a - b for a, b in zip(angles(sample), angles(reference)))
    # Local tangent plane, adequate for nearby fixes. Wrap across the date line.
    lat, lon, _ = sample
    north, east, _ = reference
    return (((lon - east + 180) % 360 - 180) * 111195 * math.cos(math.radians(north)),
            (lat - north) * 111195)


class Display:
    def __init__(self, window, kind):
        import tkinter as tk
        self.kind = kind
        self.reference = None
        self.seen = None
        self.closed = False
        window.title("PocketBridge · " + ("Local position" if kind == "location" else "Tilt"))
        window.configure(bg="#102332")
        window.protocol("WM_DELETE_WINDOW", self.finish)
        self.canvas = tk.Canvas(window, width=400, height=360, bg="#102332", highlightthickness=0)
        self.canvas.pack()
        self.canvas.create_line(36, 180, 364, 180, fill="#496676")
        self.canvas.create_line(200, 16, 200, 344, fill="#496676")
        for radius in (50, 100, 150):
            self.canvas.create_oval(200-radius, 180-radius, 200+radius, 180+radius, outline="#345465")
        self.legend = tk.Label(window, text="Waiting for a reading", fg="#cbebf9", bg="#102332", pady=10)
        self.legend.pack()
        tk.Button(window, text="Set next reading as zero", command=self.reset).pack(pady=12)

    def finish(self):
        self.closed = True
        self.reset()

    def reset(self, message="Waiting for a reading"):
        self.seen = self.reference = None
        self.canvas.delete("sample")
        self.legend.config(text=message)

    def expire(self):
        if self.seen is not None and time.monotonic() - self.seen > (20 if self.kind == "location" else 1):
            self.reset("Stale · waiting for a fresh reading")

    def draw(self, sample):
        delta = offset(self.kind, sample, self.reference or sample)
        if delta is None:
            self.reset("Accelerometer unavailable")
            return
        if self.reference is None:
            self.reference = sample
        self.seen = time.monotonic()
        east, north = delta
        self.canvas.delete("sample")
        if self.kind == "location":
            uncertainty = sample[2] + self.reference[2]
            scale = 150 / max(50, math.hypot(east, north) + uncertainty)
            x, y, r = 200 + scale * east, 180 - scale * north, scale * uncertainty
            self.canvas.create_oval(x-r, y-r, x+r, y+r, outline="#ffb967", tags="sample")
            label = f"East {east:.0f} m   North {north:.0f} m   Radii sum {uncertainty:.0f} m"
        else:
            scale = 150 / max(45, math.hypot(east, north))
            x, y = 200 + scale * east, 180 - scale * north
            label = f"X {east:+.1f}°    Y {north:+.1f}°"
        self.canvas.create_oval(x-6, y-6, x+6, y+6, fill="#51ebce", tags="sample")
        self.legend.config(text=label)


async def receive(display, token):
    async with ClientSession() as client:
        async with client.ws_connect("http://127.0.0.1:8765/api/v1/" + display.kind,
                                     headers={"Authorization": "Bearer " + token},
                                     max_msg_size=2048, compress=0) as ws:
            async for packet in ws:
                if packet.type == WSMsgType.TEXT:
                    display.draw(json.loads(packet.data)[display.kind])


async def main(kind):
    import tkinter as tk
    name = "POCKETBRIDGE_" + kind.upper() + "_TOKEN"
    token = os.environ.pop(name, "")
    if not token:
        raise SystemExit("Set " + name + " first.")
    window = tk.Tk()
    display = Display(window, kind)
    task = asyncio.create_task(receive(display, token))
    try:
        while not display.closed and not task.done():
            window.update()
            display.expire()
            await asyncio.sleep(.025)
        if task.done():
            task.result()
    except (ClientError, OSError, ValueError, KeyError, TypeError):
        raise SystemExit("Feed unavailable. Check the phone, CLI receiver and matching token.") from None
    finally:
        display.finish()
        window.destroy()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


if __name__ == "__main__":
    if sys.argv[1:] not in (["location"], ["motion"]):
        raise SystemExit("Choose motion or location.")
    asyncio.run(main(sys.argv[1]))
