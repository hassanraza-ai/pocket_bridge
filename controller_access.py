"""Controller setup without granting general uinput access to the desktop user."""
import asyncio
import os
from pathlib import Path
import struct

HELPER = Path("/usr/lib/pocketbridge/ui/open_controller.py")


class Controller:
    def __init__(self, kind, lost):
        if kind not in ("tablet", "game"):
            raise ValueError("Invalid controller")
        self.kind, self.disconnected = kind, lost
        self.packet = struct.Struct("!BHHH" if kind == "tablet" else "!Bbb")
        self.process = None
        self.closed = False

    async def open(self):
        if not HELPER.is_file() or HELPER.stat().st_uid or HELPER.stat().st_mode & 0o022:
            raise RuntimeError("Install the Linux desktop package")
        self.process = proc = await asyncio.create_subprocess_exec(
            "/usr/bin/pkexec", "--disable-internal-agent", str(HELPER), self.kind,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, env={k: v for k, v in os.environ.items()
                if k in ("PATH", "LANG", "DISPLAY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS")})
        if await proc.stdout.readline() != b"READY\n":
            if await proc.wait() == 126:
                raise PermissionError("Authorization dismissed")
            raise RuntimeError("Controller setup failed")
        asyncio.create_task(self.watch(proc))

    async def watch(self, proc):
        await proc.wait()
        if not self.closed:
            self.closed = True
            self.disconnected()

    def apply(self, *values):
        pipe = self.process.stdin
        if self.closed or pipe.is_closing() or pipe.transport.get_write_buffer_size() > 4096:
            raise RuntimeError("Controller unavailable")
        pipe.write(self.packet.pack(*values))

    def close(self):
        self.closed = True
        if self.process:
            self.process.stdin.close()
