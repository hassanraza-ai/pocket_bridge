"""Opt-in Linux playback to one Android client over the authenticated link."""
import asyncio
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import time

from outputs import pulse

# Type 8, 20 ms of stereo signed 16-bit little-endian PCM at 48 kHz.
SIZE = 960 * 4


class Output:
    """A dedicated FIFO receives only streams routed to the new sink."""
    def __init__(self):
        self.name = "pb_phone_" + secrets.token_hex(8)
        self.module = self.directory = self.fd = None

    def open(self):
        runtime = os.getenv("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
        if not re.fullmatch(r"/[a-zA-Z0-9/_.-]+", runtime):
            raise ValueError("Unsupported runtime path")
        self.directory = tempfile.TemporaryDirectory(prefix="pbaudio-", dir=runtime)
        fifo = Path(self.directory.name) / "out"
        os.mkfifo(fifo, 0o600)
        self.fd = os.open(fifo, os.O_RDWR | os.O_NONBLOCK | os.O_NOFOLLOW)
        previous = pulse("get-default-sink")
        if not previous:
            raise OSError("No current audio output")
        self.module = pulse("load-module", "module-pipe-sink", "sink_name=" + self.name,
                            "use_system_clock_for_timing=yes", "file=" + str(fifo), "format=s16le", "rate=48000", "channels=2",
                            "sink_properties=device.description=PocketBridge_Phone")
        # Some desktops switch to any newly attached output. Do not send
        # samples in that case. Leave existing default routing up to the user.
        if pulse("get-default-sink") == self.name:
            raise OSError("Automatic output switch detected")

    def close(self):
        try:
            if self.module is not None:
                pulse("unload-module", self.module)
        finally:
            self.module = None
            if self.fd is not None:
                os.close(self.fd)
                self.fd = None
            if self.directory:
                self.directory.cleanup()
                self.directory = None


class Speaker:
    """A single decision is valid only for the requesting foreground session."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.ticket = self.task = None
        self.phase = None
        self.closing = False
        self.sent = self.dropped = 0

    def request(self):
        if self.phase:
            return False
        self.ticket = secrets.token_hex(16)
        self.phase = "requested"
        return True

    def approve(self, ticket, ws):
        if not self.ticket or not secrets.compare_digest(ticket, self.ticket) or ws.closed:
            return False
        self.ticket = None
        self.phase = "starting"
        self.task = asyncio.create_task(self.stream(ws))
        return True

    async def stop(self):
        if self.task:
            if not self.closing:
                self.task.cancel()
            await asyncio.shield(asyncio.gather(self.task, return_exceptions=True))
        self.reset()

    async def stream(self, ws):
        sink = Output()
        loop = asyncio.get_running_loop()
        buffer = bytearray()
        blocks = asyncio.Queue(4)
        attached = False
        opening = asyncio.create_task(asyncio.to_thread(sink.open))

        def capture():
            try:
                chunk = os.read(sink.fd, 65536)
            except BlockingIOError:
                return
            except OSError:
                loop.remove_reader(sink.fd)
                if blocks.full():
                    blocks.get_nowait()
                blocks.put_nowait(None)
                return
            buffer.extend(chunk)
            while len(buffer) >= SIZE:
                if blocks.full():
                    blocks.get_nowait()
                    self.dropped += 1
                blocks.put_nowait((time.monotonic(), b"\x08" + buffer[:SIZE]))
                del buffer[:SIZE]

        try:
            await asyncio.shield(opening)
            if ws.closed:
                return
            await ws.send_str("speaker:on")
            self.phase = "active"
            loop.add_reader(sink.fd, capture)
            attached = True
            deadline = time.monotonic()
            while not ws.closed:
                block = await blocks.get()
                if block is None:
                    raise OSError("Playback pipe closed")
                when, data = block
                await asyncio.sleep(max(0, deadline - time.monotonic()))
                if time.monotonic() - when > .1:
                    self.dropped += 1
                    continue
                await asyncio.wait_for(ws.send_bytes(data), .5)
                self.sent += 1
                deadline = max(deadline + .020, time.monotonic() - .020)
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError, TimeoutError):
            self.phase = "failed"
            if not ws.closed:
                try:
                    await ws.send_str("speaker:off")
                except (OSError, RuntimeError):
                    pass
        finally:
            # The peer can disconnect while we are already unwinding an error.
            # Never inject a second cancellation into the cleanup sequence.
            self.closing = True
            # A cancelled to_thread may still be creating the module.
            await asyncio.gather(opening, return_exceptions=True)
            if attached:
                loop.remove_reader(sink.fd)
            try:
                await asyncio.to_thread(sink.close)
            except (OSError, subprocess.SubprocessError):
                self.phase = "cleanup failed"
