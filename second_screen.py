"""Opt-in Sway output, limited to the exact virtual display created for this session."""
import asyncio
from io import BytesIO
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import time

from PIL import Image

from linux_av import host_env


SIZES = {"wide": (1280, 720), "compact": (960, 540), "portrait": (720, 1280)}
MAX_JPEG = 512 * 1024


class DisplayError(RuntimeError):
    pass


def run(*args):
    return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=2, check=True, env=host_env()).stdout


def sway(kind, *args):
    return json.loads(run("/usr/bin/swaymsg", "-r", "-t", kind, *args))


def command(action):
    replies = sway("command", action)
    if not replies or not all(item["success"] for item in replies):
        raise DisplayError("Compositor rejected the requested change")


def outputs():
    return {item["name"]: item for item in sway("get_outputs")}


def layout(entries):
    return {name: (item["id"], item["active"], item["rect"], item["scale"], item["transform"])
            for name, item in entries.items()}


def supported():
    if not (os.environ.get("SWAYSOCK") and os.environ.get("WAYLAND_DISPLAY")
            and Path("/usr/bin/swaymsg").is_file() and Path("/usr/bin/grim").is_file()):
        return False
    version = sway("get_version")
    return (version["major"], version["minor"]) >= (1, 8)


def jpeg(name):
    if not re.fullmatch("HEADLESS-[0-9]+", name):
        raise DisplayError("Not a headless output")
    # PPM works with grim builds that omit the optional JPEG encoder.
    raw = run("/usr/bin/grim", "-s", "1", "-o", name, "-t", "ppm", "-")
    result = BytesIO()
    with Image.open(BytesIO(raw)) as picture:
        if picture.format != "PPM" or picture.size not in SIZES.values():
            raise DisplayError("Unexpected capture geometry")
        picture.save(result, "JPEG", quality=72)
    return result.getvalue()


class SwayDisplay:
    def __init__(self):
        self.name = self.node = None
        self.original = {}
        self.size = None

    def open(self, mode):
        if mode not in SIZES or self.name or not supported():
            raise DisplayError("Choose a supported output and start Sway 1.8+ with grim")
        before = outputs()
        active = [v["rect"] for v in before.values() if v["active"]]
        if not active:
            raise DisplayError("No active primary desktop")
        self.original = layout(before)
        right = max(r["x"] + r["width"] for r in active)
        top = min(r["y"] for r in active)
        command("create_output")
        after = outputs()
        created = after.keys() - before.keys()
        if len(created) != 1 or not re.fullmatch("HEADLESS-[0-9]+", next(iter(created))):
            raise DisplayError("Could not identify one new headless output")
        self.name, = created
        self.node = after[self.name]["id"]
        self.size = SIZES[mode]
        width, height = self.size
        self.rect = dict(x=right, y=top, width=width, height=height)
        # An explicit position can push Sway's automatically positioned primary
        # monitor aside. Let Sway append the output, then verify the entire layout.
        command(f"output {self.name} mode --custom {width}x{height} scale 1 transform normal")
        # Sway can acknowledge the request before the Wayland commit completes.
        deadline = time.monotonic() + 2
        while True:
            try:
                self.check()
                break
            except DisplayError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(.05)

    def check(self):
        current = outputs()
        item = current.pop(self.name, None)
        if (not item or not item["active"] or item["id"] != self.node or item["rect"] != self.rect
                or item["scale"] != 1 or item["transform"] != "normal" or layout(current) != self.original):
            raise DisplayError("Layout changed")

    def frame(self):
        self.check()
        raw = jpeg(self.name)
        self.check()
        if not 0 < len(raw) <= MAX_JPEG:
            raise DisplayError("Use the compact resolution")
        with Image.open(BytesIO(raw)) as picture:
            if picture.format != "JPEG" or picture.size != self.size:
                raise DisplayError("Unexpected frame dimensions")
        return raw

    def close(self):
        if self.name is None:
            return
        current = outputs().get(self.name)
        if not current:
            self.name = None
            return
        if current["id"] != self.node:
            raise DisplayError("Output replaced. Leave the replacement alone.")
        command(f"output {self.name} unplug")
        deadline = time.monotonic() + 1
        while self.name in outputs():
            if time.monotonic() >= deadline:
                raise DisplayError("Output removal not confirmed")
            time.sleep(.05)
        self.name = None


class Extension:
    """At most one JPEG in transit. No output is created before desktop approval."""
    def __init__(self, ws, display=None, timeout=4):
        self.ws = ws
        self.display = display or SwayDisplay()
        self.ticket = secrets.token_hex(16)
        self.deadline = time.monotonic() + 45
        self.phase = "requested"
        self.task = self.pending = None
        self.timeout = timeout
        self.sent = 0
        self.wake = asyncio.Event()
        self.stopping = False
        self.cleanup_failed = False

    def approve(self, ticket, mode):
        if (self.phase != "requested" or self.stopping or self.ws.closed or mode not in SIZES
                or self.ticket != ticket or time.monotonic() >= self.deadline):
            return False
        self.phase = "starting"
        self.ticket = None
        self.task = asyncio.create_task(self.stream(mode))
        return True

    def acknowledge(self, message):
        if self.pending is None or message != f"screen:ack:{self.pending}":
            return False
        self.pending = None
        self.wake.set()
        return True

    async def stream(self, mode):
        try:
            await asyncio.to_thread(self.display.open, mode)
            if self.stopping or self.ws.closed:
                return
            self.phase = "active"
            while not self.stopping and not self.ws.closed:
                start = time.monotonic()
                frame = await asyncio.to_thread(self.display.frame)
                if self.stopping or self.ws.closed:
                    break
                self.wake.clear()
                self.sent += 1
                self.pending = self.sent
                packet = bytes([12]) + self.sent.to_bytes(4, "big") + frame
                await asyncio.wait_for(self.ws.send_bytes(packet), self.timeout)
                await asyncio.wait_for(self.wake.wait(), self.timeout)
                await asyncio.sleep(max(0, 1/12 - (time.monotonic() - start)))
        except Exception:
            self.phase = "failed"
            if not self.ws.closed and not self.stopping:
                try:
                    await asyncio.wait_for(self.ws.send_str("screen:off"), 1)
                except (OSError, RuntimeError, TimeoutError):
                    pass
        finally:
            self.pending = None
            try:
                await asyncio.to_thread(self.display.close)
            except Exception:
                self.cleanup_failed = True

    async def stop(self):
        self.stopping = True
        self.ticket = self.pending = None
        self.wake.set()
        if self.task:
            await asyncio.shield(self.task)
