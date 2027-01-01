"""One local confirmation for one pinned phone connection. No persistent state."""
import asyncio
import secrets
import time


class Invitations:
    def __init__(self, now=time.monotonic, wait_seconds=30):
        self.now = now
        self.wait_seconds = wait_seconds
        self.pending = None
        self.reset()

    def reset(self, reason=None, manual=False):
        if self.pending is not None and not self.pending.done():
            self.pending.set_result(False)
        self.pending = None
        self.number = self.ticket = None
        self.reason = reason
        self.manual = manual
        self.token = secrets.token_hex(16)
        self.deadline = self.now() + 120

    def payload(self, url):
        if self.manual:
            return url
        if not self.pending and self.now() >= self.deadline:
            self.reset()
        return "PBSCAN1\n" + self.token + "\n" + url

    def decide(self, ticket, approved):
        if (not self.pending or self.pending.done() or ticket != self.ticket
                or self.now() >= self.deadline):
            return False
        if not approved:
            self.reason = "declined"
        self.pending.set_result(approved)
        return True

    async def confirm(self, token, ws, save):
        if self.manual or not secrets.compare_digest(self.token.encode(), token.encode()):
            return False
        if self.pending is not None:
            self.reset("conflict")
            return False
        if self.now() >= self.deadline:
            self.reset("expired")
            return False
        self.reason = None
        self.save = save
        self.number = f"{secrets.randbelow(1000000):06d}"
        self.ticket = secrets.token_hex(16)
        self.deadline = self.now() + self.wait_seconds
        request = self.pending = asyncio.get_running_loop().create_future()
        incoming = None
        approved = False
        try:
            await ws.send_str("compare:" + self.number)
            # Wait for the local decision and detect a closed socket, duplicate
            # credentials or early data. No sensor packet is queued for later.
            incoming = asyncio.create_task(ws.receive())
            done, _ = await asyncio.wait((request, incoming),
                timeout=max(0, self.deadline - self.now()), return_when=asyncio.FIRST_COMPLETED)
            # An empty result is the event loop's timeout. On a coarse Windows
            # clock this may arrive a tick before the next monotonic reading.
            if not done and self.pending is request:
                self.reason = "expired"
            if incoming not in done:
                incoming.cancel()
            await asyncio.gather(incoming, return_exceptions=True)
            approved = (self.pending is request and request in done and request.result()
                        and incoming.cancelled() and not ws.closed and self.now() < self.deadline)
            return approved
        finally:
            if incoming and not incoming.done():
                incoming.cancel()
            if self.pending is request:
                reason = self.reason or ("expired" if self.now() >= self.deadline else "cancelled")
                self.reset(None if approved else reason)
