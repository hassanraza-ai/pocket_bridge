"""Single-session file relay. Never touches the filesystem."""
import asyncio
import json
import secrets
import unicodedata

from aiohttp import web, WSMsgType

LIMIT = 32 * 1024 * 1024
CHUNK = 64 * 1024


def offer(text):
    if len(text) > 1024:
        raise ValueError
    item = json.loads(text)
    if type(item) is not dict or set(item) != {"name", "size"}:
        raise ValueError
    name, size = item["name"], item["size"]
    if (type(name) is not str or not name or len(name.encode()) > 240
            or name != name.strip(" .") or any(c in '/\\:*?"<>|' or
                unicodedata.category(c).startswith("C") for c in name)
            or type(size) is not int or not 1 <= size <= LIMIT):
        raise ValueError
    return name, size


class Relay:
    def __init__(self):
        self.tokens = {side: secrets.token_urlsafe(32) for side in (True, False)}
        self.peers = {}
        self.sender = None
        self.remaining = 0
        self.phase = "idle"
        self.closed = False

    async def stop(self, invalid=None):
        if self.closed:
            return
        self.closed = True
        peers = list(self.peers.values())
        self.peers.clear()
        self.tokens.clear()
        await asyncio.shield(asyncio.gather(
            *(ws.close(code=1008 if ws is invalid else 1000) for ws in peers),
            return_exceptions=True))

    async def connect(self, request, phone):
        ws = web.WebSocketResponse(max_msg_size=CHUNK + 1, timeout=1, compress=False, heartbeat=15)
        await ws.prepare(request)
        try:
            first = await ws.receive(timeout=10)
            if (self.closed or phone in self.peers or first.type != WSMsgType.TEXT
                    or not secrets.compare_digest(first.data.encode(), self.tokens[phone].encode())):
                await ws.close(code=1008)
                return ws
            self.peers[phone] = ws
            if len(self.peers) == 2:
                await asyncio.gather(*(peer.send_str("ready") for peer in self.peers.values()))
            async for msg in ws:
                if self.closed or len(self.peers) != 2:
                    break
                await asyncio.wait_for(self.route(phone, msg), 10)
        except (ValueError, RecursionError, TimeoutError, ConnectionError):
            if self.peers.get(phone) is ws:
                await self.stop(invalid=ws)
            else:
                await ws.close(code=1008)
        finally:
            if self.peers.get(phone) is ws:
                await self.stop()
        return ws

    async def route(self, phone, msg):
        other = self.peers[not phone]
        text = msg.data if msg.type == WSMsgType.TEXT else None
        if self.phase == "idle" and text:
            name, size = offer(text)
            self.sender = phone
            self.phase = "offered"
            self.remaining = size
            await other.send_json({"name": name, "size": size})
        elif self.phase == "offered" and phone != self.sender and text in ("accept", "decline"):
            self.phase = "sending" if text == "accept" else "idle"
            await other.send_str("next" if text == "accept" else "declined")
        elif (self.phase == "sending" and phone == self.sender and msg.type == WSMsgType.BINARY
              and len(msg.data) == min(self.remaining, CHUNK)):
            self.remaining -= len(msg.data)
            self.phase = "ack"
            await other.send_bytes(msg.data)
        elif self.phase == "ack" and phone != self.sender and text == "received":
            self.phase = "sending" if self.remaining else "idle"
            await other.send_str("next" if self.remaining else "done")
        else:
            raise ValueError("Unexpected file message")
