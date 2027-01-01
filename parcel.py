"""A single, explicitly selected transfer over the native session.

Only the inherited desktop socket can choose a path. Remote metadata is
display-only. Receiving files remain private until the digest matches.
"""
import asyncio
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import stat
import tempfile

from transfer import LIMIT, CHUNK, offer

TEXT_LIMIT = 4096


def metadata(kind, name, size):
    if kind not in ("file", "text") or type(size) is not int or not 0 <= size <= LIMIT:
        raise ValueError
    if kind == "text" and (name != "Text" or not 1 <= size <= TEXT_LIMIT):
        raise ValueError
    # Share the browser filename policy. Native file offers may be empty.
    offer(json.dumps({"name": name, "size": size or 1}, ensure_ascii=False))
    return dict(kind=kind, name=name, size=size)


class Parcel:
    def __init__(self, ws):
        self.ws = ws
        self.lock = asyncio.Lock()
        self.ticket = secrets.token_hex(16)
        self.phase = "idle"
        self.item = None
        self.incoming = False
        self.offset = 0
        self.digest = hashlib.sha256()
        self.stream = self.temporary = self.destination = self.text = None
        self.paused = False
        self.owed = False

    def report(self):
        return dict(ticket=self.ticket, phase=self.phase, incoming=self.incoming,
                    item=self.item, offset=self.offset, paused=self.paused, text=self.text)

    def cleanup(self):
        if self.stream:
            try:
                self.stream.close()
            finally:
                self.stream = None
                if self.temporary:
                    self.temporary.unlink(missing_ok=True)
                    self.temporary = None

    async def stop(self):
        async with self.lock:
            self.ticket = self.text = self.item = None
            self.phase = "stopped"
            try:
                await asyncio.to_thread(self.cleanup)
            except OSError:
                pass

    def source(self, kind, value):
        if kind == "text":
            data = value.encode()
            if b"\0" in data:
                raise ValueError
            self.item = metadata("text", "Text", len(data))
            self.stream = io.BytesIO(data)
        else:
            path = Path(value)
            if not path.is_absolute() or not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            self.stream = os.fdopen(fd, "rb")
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError
            self.item = metadata("file", path.name, info.st_size)

    def sink(self, path):
        if self.item["kind"] == "text":
            self.stream = io.BytesIO()
            return
        self.destination = Path(path)
        if not self.destination.is_absolute() or os.path.lexists(self.destination):
            raise ValueError
        fd, temp = tempfile.mkstemp(prefix=".pocketbridge-", dir=self.destination.parent)
        self.temporary = Path(temp)
        self.stream = os.fdopen(fd, "wb")

    def commit(self):
        if self.destination:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            # Atomic on a single filesystem, including if a file appeared during transfer.
            os.link(self.temporary, self.destination, follow_symlinks=False)
        else:
            text = self.stream.getvalue().decode("utf-8")
            if "\0" in text:
                raise ValueError
            self.text = text
        self.cleanup()

    async def send(self, data):
        await self.ws.send_str("parcel:" + data)

    async def next(self):
        if self.paused:
            self.owed = True
            return
        self.owed = False
        if self.incoming:
            self.phase = "receiving"
            await self.send("next")
            return
        count = min(CHUNK, self.item["size"] - self.offset)
        data = await asyncio.to_thread(self.stream.read, count or 1)
        if len(data) != count:
            raise ValueError
        if count:
            self.digest.update(data)
            self.offset += count
            self.phase = "sending"
            await self.ws.send_bytes(b"\x0d" + data)
        else:
            self.phase = "verifying"
            await self.send("digest:" + self.digest.hexdigest())

    async def local(self, request):
        async with self.lock:
            if not self.ticket or request.get("ticket") != self.ticket:
                return
            action, value = request.get("action"), request.get("value")
            if action in ("file", "text") and self.phase == "idle" and isinstance(value, str):
                await asyncio.to_thread(self.source, action, value)
                self.phase = "offered"
                await self.send("offer:" + json.dumps(self.item))
            elif self.phase == "review" and action == "accept":
                if not isinstance(value, str):
                    raise ValueError
                await asyncio.to_thread(self.sink, value)
                await self.next()
            elif self.phase == "review" and action == "decline":
                self.phase = "declined"
                await self.send("declined")
            elif self.phase in ("sending", "receiving") and action in ("pause", "resume"):
                self.paused = action == "pause"
                if not self.paused and self.owed:
                    await self.next()

    async def receive(self, raw):
        async with self.lock:
            if self.owed or not self.ticket:
                raise ValueError
            if isinstance(raw, str) and raw.startswith("parcel:") and len(raw) <= 2048:
                data = raw[7:]
            elif isinstance(raw, bytes) and raw[:1] == b"\x0d":
                data = None
            else:
                raise ValueError
            if self.phase == "idle" and data and data.startswith("offer:"):
                item = json.loads(data[6:])
                if type(item) is not dict or set(item) != {"kind", "name", "size"}:
                    raise ValueError
                self.item = metadata(item["kind"], item["name"], item["size"])
                self.incoming = True
                self.phase = "review"
            elif self.phase == "offered" and data == "declined":
                await asyncio.to_thread(self.cleanup)
                self.phase = "declined"
            elif self.phase in ("offered", "sending") and data == "next":
                await self.next()
            elif self.phase == "verifying" and data == "done":
                await asyncio.to_thread(self.cleanup)
                self.phase = "done"
            elif self.phase == "receiving" and self.offset < self.item["size"] and data is None:
                block = raw[1:]
                if len(block) != min(CHUNK, self.item["size"] - self.offset):
                    raise ValueError
                if await asyncio.to_thread(self.stream.write, block) != len(block):
                    raise OSError("Short write")
                self.digest.update(block)
                self.offset += len(block)
                await self.next()
            elif (self.phase == "receiving" and self.offset == self.item["size"]
                  and data == "digest:" + self.digest.hexdigest()):
                await asyncio.to_thread(self.commit)
                self.phase = "done"
                await self.send("done")
            else:
                raise ValueError
