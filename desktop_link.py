"""Native window transport. One inherited, unnamed Unix socket per receiver."""
import asyncio
import base64
import io
import json
import socket
import time

import qrcode
import tether
from input_session import InputSession
from pairing_store import is_protected


def encode(data):
    return base64.b64encode(data).decode("ascii")


class Panel:
    def __init__(self):
        self.session = self.qr = self.payload = None
        self.events = asyncio.Queue(16)
        self.attach(None)

    def attach(self, session):
        if self.session:
            if self.session.invitations:
                self.session.invitations.reset()
            self.session.viewers.discard(self.events)
        while not self.events.empty():
            self.events.get_nowait()
        self.session = session
        self.qr = self.payload = None
        if session:
            session.viewers.add(self.events)
        else:
            self.waiting = {"phase": "waiting", "remembered": tether.key_path().is_file(),
                            "protected": is_protected(tether.key_path())}

    def report(self):
        s = self.session
        if not s:
            return self.waiting
        if getattr(s, "lan_done", False):
            return {"phase": "waiting", "remembered": False}
        status = json.loads(s.state())
        state = dict(phase="pair", remembered=status["remembered"], setup=s.setup,
                     protected=bool(s.trust and s.trust.store.item),
                     displayWarning=s.display_warning, rejected=s.pair_error, address=s.phone_url)
        if status["code"]:
            invite = s.invitations
            if invite.pending:
                self.qr = self.payload = None
                return dict(state, compare=invite.number, ticket=invite.ticket, saving=invite.save)
            payload = invite.payload(s.qr_url)
            if payload != self.payload:
                png = io.BytesIO()
                qrcode.make(payload, box_size=5, border=4).save(png, format="PNG")
                self.qr, self.payload = encode(png.getvalue()), payload
            return dict(state, code=status["code"] if invite.manual else None,
                        issue=invite.reason, qr=self.qr)
        self.qr = self.payload = None
        frame = None
        peak = 0
        while not self.events.empty():
            event = self.events.get_nowait()
            if isinstance(event, bytes):
                frame = event
            elif event:
                peak = max(peak, json.loads(event).get("peak", 0))
        outputs = s.outputs
        state.update(expected=s.expected, document=s.document, arrivals=s.arrivals, enabled=outputs.backend.enabled,
                     phase="standby" if s.standby else "live", peak=peak,
                     delivered=outputs.delivered, drops=outputs.drops,
                     failed=sorted(outputs.failed), at=time.monotonic())
        if getattr(s, "approvals", None) and isinstance(s.approvals, dict):
            state["allowedInputs"] = sorted(s.approvals)
        if s.parcel:
            state["parcel"] = s.parcel.report()
        if s.extension:
            ext = s.extension
            state.update(screen=ext.phase, screenTicket=ext.ticket, frames=ext.sent,
                         monitor=ext.display.name, geometry=ext.display.size)
        if s.radios:
            state["radios"] = s.radios.report()
        if s.readings.last:
            state["readings"] = s.readings.labels()
        if s.speaker and s.speaker.phase:
            state.update(speaker=s.speaker.phase, speakerTicket=s.speaker.ticket,
                         played=s.speaker.sent, skipped=s.speaker.dropped)
        for name, grant in (("touch", s.pad), ("game", s.game), ("tablet", s.tablet)):
            if grant.status():
                state.update(input=name, permission=grant.status())
                break
        if s.remote.status():
            state.update(input=s.remote.mode, permission=s.remote.status())
        if isinstance(getattr(s, "input_request", None), InputSession):
            state.update(s.input_request.report())
        if frame:
            state["jpeg"] = encode(frame)
            state["size"] = s.preview_size
        return state

    async def write(self, writer):
        last = None
        while True:
            message = json.dumps(self.report()).encode()
            if message != last:
                writer.write(message + b"\n")
                await writer.drain()
                last = message
            await asyncio.sleep(.125)

    async def commands(self, reader):
        while True:
            message = await reader.readline()
            if message in (b"pair-manual\n", b"pair-scan\n"):
                s = self.session
                if s and not getattr(s, "lan", None) and not s.sender and not s.invitations.pending:
                    s.rotate()
                    s.invitations.reset(manual=message == b"pair-manual\n")
                continue
            if message.startswith((b"pair-accept ", b"pair-decline ")):
                s = self.session
                if s and not s.sender:
                    verb, _, ticket = message.strip().partition(b" ")
                    s.invitations.decide(ticket.decode("ascii"), verb == b"pair-accept")
                continue
            if message.startswith(b"parcel "):
                s = self.session
                if s and s.parcel and s.sender and not s.sender.closed:
                    parcel = s.parcel
                    try:
                        await parcel.local(json.loads(message[7:]))
                    except (ValueError, OSError, TypeError):
                        if not parcel.ws.closed:
                            await parcel.ws.close(code=1011)
                continue
            if message.startswith(b"allow-screen "):
                s = self.session
                parts = message.decode("ascii").split()
                if len(parts) == 3 and s and s.extension and s.sender and not s.sender.closed:
                    s.extension.approve(parts[1], parts[2])
                continue
            if message.startswith(b"radios "):
                s = self.session
                parts = message.decode("ascii").split()
                if len(parts) == 3 and s and s.radios and s.sender and not s.sender.closed:
                    command = s.radios.command(*parts[1:])
                    if command:
                        try:
                            await s.sender.send_str(command)
                        except ConnectionError:
                            pass
                continue
            if message == b"forget-inputs\n":
                s = self.session
                if s and s.standby:
                    s.clear_approvals()
                continue
            if message.startswith((b"allow-input ", b"deny-input ")):
                s = self.session
                if s and s.sender and not s.sender.closed:
                    parts = message.decode("ascii").split()
                    if len(parts) != 3:
                        continue
                    action, name, token = parts
                    if isinstance(getattr(s, "input_request", None), InputSession):
                        s.input_request.decide(self, name, token, action == "allow-input")
                        continue
                    if action != "allow-input":
                        continue
                    grant = {"touch": s.pad, "game": s.game, "tablet": s.tablet}.get(name)
                    if name in ("keys", "remote", "slides", "media") and s.remote.mode == name:
                        grant = s.remote
                    try:
                        if grant and grant.approve(self, token):
                            await s.sender.send_str(name + ":on")
                    except Exception:
                        if grant:
                            grant.revoke()
                        if s.sender and not s.sender.closed:
                            await s.sender.send_str(name + ":off")
                            await s.sender.close()
                continue
            if message.startswith(b"allow-speaker ") and len(message) == 47:
                s = self.session
                if s and s.sender and s.speaker:
                    s.speaker.approve(message[14:-1].decode("ascii"), s.sender)
                continue
            if message != b"stop\n":
                return  # Window quit, EOF or invalid command
            s = self.session
            if s and s.sender:
                await s.sender.close()


async def run(args, main):
    channel = socket.socket(fileno=args.desktop_fd)
    if channel.family != socket.AF_UNIX or channel.type != socket.SOCK_STREAM:
        channel.close()
        raise ValueError("Expected the desktop socket")
    reader, writer = await asyncio.open_connection(sock=channel, limit=65536)
    args.panel = panel = Panel()
    import trusted_lan
    service = trusted_lan if getattr(args, "trusted_interface", None) else tether
    tasks = [asyncio.create_task(fn) for fn in
             (service.serve(args, main), panel.commands(reader), panel.write(writer))]
    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (BrokenPipeError, ConnectionResetError):
        pass
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        writer.close()
