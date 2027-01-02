"""Scoped Linux input approvals, independent of pairing and ongoing call media."""
import asyncio
import os
import time

from portal_input import Portal


class InputSession:
    def __init__(self, name, grant, sender, kernel=False, timeout=45, portal=Portal):
        self.name, self.grant, self.sender = name, grant, sender
        self.deadline = time.monotonic() + timeout
        self.phase = "pending"
        self.watching = False
        self.portal = portal if kernel and not os.access("/dev/uinput", os.W_OK) else None
        self.task = None
        self.timer = asyncio.get_running_loop().call_later(timeout, self.expire)

    def report(self):
        return dict(input=self.name, permission=self.grant.status() or self.phase,
                    portal=bool(self.portal), inputState=self.phase)

    async def sync(self):
        self.watching = True
        await self.sender.send_str("input:" + self.phase)

    def expire(self):
        if self.phase in ("pending", "opening"):
            self.finish("expired")

    def finish(self, reason):
        if self.phase not in ("pending", "opening", "active"):
            return
        self.phase = reason
        self.timer.cancel()
        if self.task and self.task is not asyncio.current_task():
            self.task.cancel()
        self.grant.revoke()
        if reason != "closed" and not self.sender.closed:
            asyncio.create_task(self.tell("input:" + reason if self.watching else self.name + ":off"))

    async def tell(self, text):
        try:
            await self.sender.send_str(text)
        except (OSError, RuntimeError):
            await self.sender.close()

    def decide(self, owner, name, token, allow):
        if (self.phase != "pending" or name != self.name or self.sender.closed
                or not self.grant.nonce or self.grant.nonce != token):
            return
        if time.monotonic() >= self.deadline:
            self.expire()
            return
        if not allow:
            self.finish("declined")
            return
        self.grant.nonce = None
        self.phase = "opening"
        self.task = asyncio.create_task(self.activate(owner))

    async def activate(self, owner):
        backend = None
        try:
            if self.watching:
                await self.tell("input:opening")
            if self.portal:
                backend = self.portal(self.name, lambda: self.finish("revoked"))
                await backend.open()
            else:
                backend = self.grant.factory()
            if self.phase != "opening" or self.sender.closed or time.monotonic() >= self.deadline:
                self.expire()
                return
            self.grant.backend, self.grant.owner = backend, owner
            backend = None
            self.phase = "active"
            self.timer.cancel()
            await self.tell(self.name + ":on")
        except PermissionError:
            self.finish("declined" if self.portal else "unavailable")
        except Exception:
            self.finish("unavailable")
        finally:
            if backend is not None:
                backend.close()

    async def drain(self):
        if self.portal and self.phase == "active":
            await self.grant.backend.drain()
