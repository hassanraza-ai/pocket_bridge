"""PocketBridge local receiver. The phone and the dashboard use separate listeners."""
import argparse
import hashlib
import asyncio
import io
import ipaddress
import json
import math
import os
from pathlib import Path
import secrets
import subprocess
import ssl
import sys
import time
import tether
import sensor_state
from one_scan import Invitations
from input_session import InputSession
from controller_access import Controller
from phone_radios import Radios
import second_screen

from aiohttp import web, WSMsgType
from PIL import Image

from outputs import DeviceQueues, Outputs
from usb_link import Cable, CableError
from touchpad import Touchpad, LinuxPointer
from remote_input import Remote, DesktopInput, LinuxKeyboard, XKeyboard, LinuxButtons, BUTTONS
from tablet import Tablet, LinuxTablet
from gamepad import Gamepad, LinuxGamepad, WindowsGamepad
from transfer import Relay
from parcel import Parcel

WEB = Path(__file__).parent / "web"
MAX_FRAME = 512 * 1024
PCM_BYTES = 1920  # 20 ms, mono signed 16-bit little endian at 48 kHz


def pairing_url(url, pem):
    # Use the first certificate (the leaf), even for a PEM chain.
    marker = "-----END CERTIFICATE-----"
    first = pem.split("-----BEGIN CERTIFICATE-----", 1)[1].split(marker, 1)[0]
    der = ssl.PEM_cert_to_DER_cert("-----BEGIN CERTIFICATE-----" + first + marker)
    return url + "/#pb1=" + hashlib.sha256(der).hexdigest()


def decode(data):
    if not data:
        raise ValueError("empty packet")
    kind, body = data[0], data[1:]
    if kind == 1 and len(body) <= MAX_FRAME:
        # Limit dimensions before decompressing or passing pixels to drivers.
        with Image.open(io.BytesIO(body), formats=["JPEG"]) as image:
            if image.size not in ((640, 480), (1280, 720)):
                raise ValueError("invalid dimensions")
            return "video", image.convert("RGB")
    if kind == 2 and len(body) == PCM_BYTES:
        return "audio", body
    if kind == 3 and len(body) <= 512:
        values = json.loads(body.decode("utf8"))
        if (isinstance(values, list) and len(values) == 7
                and type(values[0]) in (float, int) and values[0] >= 0
                and all(v is None or (type(v) in (float, int) and abs(v) < 1e15
                                      and math.isfinite(v)) for v in values)):
            return "motion", values
    if kind == 5 and len(body) <= 128:
        fix = json.loads(body.decode("utf8"))
        if (isinstance(fix, list) and len(fix) == 3
                and all(type(v) in (int, float) for v in fix)
                and -90 <= fix[0] <= 90 and -180 <= fix[1] <= 180
                and 0 <= fix[2] <= 40075000):
            return "location", fix
    if kind == 6 and len(body) == 2 and body[0] <= 100 and body[1] <= 1:
        return "battery", [body[0], bool(body[1])]
    if kind == 10:
        return sensor_state.extension(body)
    raise ValueError("invalid packet")


class Session:
    def __init__(self, outputs, phone_url, motion_token=None, pointer=None, files=False, display=False,
                 gamepad=None):
        self.outputs = outputs
        self.phone_url = phone_url
        self.qr_url = phone_url
        self.transport = "network"
        self.lan = None
        self.lan_done = False
        self.setup = []
        self.trust = None
        self.standby = False
        self.idle_timeout = 30 * 60
        self.idle_until = None
        self.pair_error = False
        self.sender = None
        self.connecting = 0
        self.viewers = set()
        self.preview_size = None
        self.speaker = None
        self.extension = None
        self.parcel = None
        self.display_warning = False
        self.readings = sensor_state.Readings()
        self.location_token = None
        self.location_clients = set()
        self.motion_clients = set()
        self.motion_token = motion_token
        self.pad = Touchpad(pointer)
        self.game = Gamepad(gamepad)
        self.tablet = Tablet()
        self.remote = Remote()
        self.input_request = None
        self.native_input = False
        self.approvals = {}
        self.display_enabled = display
        self.display_id = None
        self.presenter = None
        self.answered = False
        self.files = files
        self.relay = None
        self.invitations = None
        self.rotate()

    def rotate(self):
        self.radios = None
        self.document = None
        self.expected = ()
        self.arrivals = {}
        self.preview_size = None
        if self.invitations:
            self.invitations.reset()
        self.nonce = secrets.token_hex(16)
        self.standby = False
        self.idle_until = None
        self.pair_error = False
        self.code = secrets.token_hex(8)
        self.expires = time.monotonic() + 300

    def state(self):
        if (not self.sender and time.monotonic() >= self.expires
                and (not self.invitations or not self.invitations.pending)):
            self.rotate()
        return json.dumps(dict(url=self.phone_url, code=None if self.sender else self.code,
                               setup=self.setup, transport=self.transport, rejected=self.pair_error, standby=self.standby,
                               remembered=bool(self.trust and self.trust.key),
                               display=self.display_id, game=self.game.status(),
                               fileToken=self.relay.tokens.get(False) if self.relay else None,
                               touch=self.pad.status(), pairing=self.qr_url if not self.sender else None))

    def publish(self, packet):
        for q in self.viewers:
            if packet is None:
                while not q.empty():
                    q.get_nowait()
            if q.full():
                q.get_nowait()
            q.put_nowait(packet)

    async def subscribe(self, request):
        # Only local CLI clients. Keep the token out of URLs and browser pages.
        location = request.path == "/api/v1/location"
        clients = self.location_clients if location else self.motion_clients
        token = self.location_token if location else self.motion_token
        if not token:
            raise web.HTTPNotFound()
        if ("Origin" in request.headers or not secrets.compare_digest(
                request.headers.get("Authorization", "").encode(),
                ("Bearer " + token).encode())):
            raise web.HTTPForbidden()
        if not self.sender or self.sender.closed:
            raise web.HTTPConflict(text="Connect the phone first")
        if ("location" if location else "motion") in self.readings.disabled:
            raise web.HTTPConflict(text="Sensor sharing stopped")
        if len(clients) >= 8:
            raise web.HTTPServiceUnavailable()
        queue = asyncio.Queue(maxsize=1)
        clients.add(queue)
        ws = web.WebSocketResponse(heartbeat=10, max_msg_size=128, compress=False)

        async def forward():
            try:
                while (packet := await queue.get()) is not None:
                    await asyncio.wait_for(ws.send_str(packet), timeout=2)
            finally:
                await ws.close()

        task = None
        try:
            await ws.prepare(request)
            task = asyncio.create_task(forward())
            async for _ in ws:
                await ws.close(code=1008)
        finally:
            clients.discard(queue)
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        return ws

    @staticmethod
    def forward_sensor(clients, packet):
        for queue in clients:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(packet)

    async def revoke_pad(self):
        self.pad.revoke()
        self.publish(None)
        if self.sender and not self.sender.closed:
            try:
                await self.sender.send_str("touch:off")
            except ConnectionError:
                pass

    def reset_inputs(self):
        self.pad.reset()
        self.pad.allow_drag = bool(self.remote.factory)
        self.remote.reset()
        self.game.reset()
        self.tablet.reset()

    def request_input(self, name, grant, ws):
        controller = None
        if grant.factory in (LinuxGamepad, LinuxTablet) and not os.access("/dev/uinput", os.W_OK):
            controller = Controller
        kernel = name not in ("tablet", "game") and self.pad.factory is LinuxPointer
        self.input_request = InputSession(name, grant, ws, kernel, approvals=self.approvals,
                                          controller=controller, timeout=90 if controller else 45)

    def clear_approvals(self):
        while self.approvals:
            _, (_, backend) = self.approvals.popitem()
            if backend is not None:
                backend.close()

    async def stop_tools(self, switching=False):
        # Revoke control synchronously before waiting for any media worker.
        if self.input_request:
            if switching:
                await self.input_request.park()
            else:
                self.input_request.finish("closed")
            self.input_request = None
        if not switching:
            self.clear_approvals()
        self.pad.revoke()
        self.remote.revoke()
        self.game.revoke()
        self.tablet.revoke()
        if self.parcel:
            await self.parcel.stop()
            self.parcel = None
        if self.extension:
            await self.extension.stop()
            self.display_warning = self.extension.cleanup_failed
            self.extension = None
        if self.speaker:
            await self.speaker.stop()
        self.display_id = self.presenter = None
        self.answered = False
        relay, self.relay = self.relay, None
        if relay:
            await relay.stop()
        for clients in (self.motion_clients, self.location_clients):
            self.forward_sensor(clients, None)
            clients.clear()
        self.readings.clear()
        self.radios = self.document = self.preview_size = None
        self.expected = ()
        self.arrivals.clear()
        await self.outputs.stop()

    async def receive(self, request):
        if self.connecting >= 8:
            raise web.HTTPServiceUnavailable()
        self.connecting += 1
        ws = web.WebSocketResponse(max_msg_size=MAX_FRAME + 2, heartbeat=10, compress=False,
                                   timeout=2)
        if self.invitations:
            ws.headers["X-PocketBridge-Desk"] = "1"
            ws.headers["X-PocketBridge-Buttons"] = "1"
            ws.headers["X-PocketBridge-Parcel"] = "1"
            ws.headers["X-PocketBridge-Screen"] = "1"
            ws.headers["X-PocketBridge-Hotspot"] = "1"
            ws.headers["X-PocketBridge-Radios"] = "1"
            ws.headers["X-PocketBridge-Document"] = "1"
            ws.headers["X-PocketBridge-Call"] = "1"
        ws.headers["X-PocketBridge-Sensors"] = "1"
        if self.native_input:
            ws.headers["X-PocketBridge-Approval"] = "1"
            ws.headers["X-PocketBridge-Controllers"] = "1"
            ws.headers["X-PocketBridge-Session"] = "1"
        if self.remote.factory:
            ws.headers["X-PocketBridge-Input"] = "1"
        try:
            await ws.prepare(request)
            try:
                msg = await ws.receive(timeout=10)
            except TimeoutError:
                return await close(ws, 1008)
        finally:
            self.connecting -= 1

        def expire_game():
            if self.sender is ws:
                self.game.revoke()
                self.tablet.revoke()
                asyncio.create_task(ws.close(code=1008))

        try:
            credential = msg.data if msg.type == WSMsgType.TEXT else ""
            enroll = bool(self.trust and credential.startswith("enroll:"))
            auto = bool(self.trust and credential.startswith("auto:") and
                        self.trust.verify(self.qr_url, self.nonce, credential[5:]))
            entered = credential[7:] if enroll else credential
            valid = (len(entered) == 16 and time.monotonic() < self.expires
                     and secrets.compare_digest(entered.encode(), self.code.encode()))
            invites = self.invitations
            if invites:
                if self.sender:
                    return await close(ws, 1008)
                if entered.startswith("scan:"):
                    if not await invites.confirm(entered[5:], ws, enroll):
                        return await close(ws, 4001)
                    valid = True
                elif invites.pending or (not auto and not invites.manual):
                    return await close(ws, 4001)
            if self.lan_done or self.sender or not (auto or valid):
                if not self.sender:
                    self.pair_error = True
                    self.publish(None)
                return await close(ws, 1008)
            self.pair_error = False
            self.reset_inputs()
            self.sender = ws
            self.standby = auto
            if auto and self.native_input:
                self.idle_until = time.monotonic() + self.idle_timeout
            self.nonce = secrets.token_hex(16)
            if enroll:
                try:
                    key = await asyncio.to_thread(self.trust.enroll)
                except OSError:
                    return await close(ws, 1011)
                await ws.send_str("remembered:" + key)
            self.publish(None)
            await ws.send_str("ready")
            video_size = None
            first_payload = True
            desk = None
            while True:
                msg = await ws.receive(timeout=15)
                if msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR):
                    break
                if (self.extension and self.extension.phase == "requested"
                        and time.monotonic() >= self.extension.deadline):
                    await ws.send_str("screen:expired")
                    return await close(ws, 1008)
                if self.idle_until is not None and time.monotonic() >= self.idle_until:
                    return await close(ws, 4002)
                if msg.type == WSMsgType.TEXT and msg.data == "ping":
                    await ws.send_str("pong")
                    continue
                if (self.native_input and not self.standby and msg.type == WSMsgType.TEXT
                        and msg.data == "session:idle"):
                    await self.stop_tools(switching=True)
                    self.reset_inputs()
                    video_size = desk = None
                    first_payload = True
                    self.standby = True
                    self.idle_until = time.monotonic() + self.idle_timeout
                    self.publish(None)
                    await ws.send_str("session:idle")
                    continue
                if (self.input_request and msg.type == WSMsgType.TEXT
                        and msg.data == "input:check"):
                    await self.input_request.sync()
                    continue
                if self.standby:
                    if msg.type != WSMsgType.TEXT or msg.data != "start":
                        return await close(ws, 1008)
                    self.standby = False
                    self.idle_until = None
                    self.publish(None)
                    continue
                if self.parcel:
                    if msg.type not in (WSMsgType.TEXT, WSMsgType.BINARY):
                        return await close(ws, 1008)
                    await self.parcel.receive(msg.data)
                    continue
                if (self.invitations and first_payload and not self.expected and msg.type == WSMsgType.TEXT
                        and msg.data == "parcel:open"):
                    first_payload = False
                    self.parcel = Parcel(ws)
                    await self.parcel.send("ready")
                    continue
                if self.extension:
                    if msg.type != WSMsgType.TEXT or not self.extension.acknowledge(msg.data):
                        return await close(ws, 1008)
                    continue
                if (self.invitations and first_payload and not self.expected
                        and msg.type == WSMsgType.TEXT and msg.data == "screen:request"):
                    first_payload = False
                    try:
                        available = await asyncio.to_thread(second_screen.supported)
                    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                        available = False
                    if not available:
                        await ws.send_str("screen:unsupported")
                        return await close(ws, 1008)
                    self.extension = second_screen.Extension(ws)
                    continue
                if self.radios:
                    if msg.type != WSMsgType.TEXT or not self.radios.receive(msg.data):
                        return await close(ws, 1008)
                    continue
                if (self.invitations and first_payload and not self.expected
                        and msg.type == WSMsgType.TEXT and msg.data == "radios:start"):
                    self.radios = Radios()
                    first_payload = False
                    continue
                if (self.invitations and first_payload and not self.expected and msg.type == WSMsgType.TEXT
                        and msg.data in ("call:video", "call:audio", "call:video,audio")):
                    # A hint for diagnostics only. It never opens an output or grants input.
                    self.expected = tuple(msg.data[5:].split(","))
                    continue
                if (msg.type == WSMsgType.TEXT and msg.data in ("document:live", "document:frozen")
                        and "video" in self.expected and (first_payload or self.document is not None)):
                    self.document = msg.data[9:]
                    continue
                if (self.invitations and self.expected and msg.type == WSMsgType.TEXT
                        and msg.data == "desk:check"):
                    now = time.monotonic()
                    if desk and now - desk[0] < .5:
                        return await close(ws, 1008)
                    delivered = self.outputs.delivered.copy()
                    rates = []
                    for i, key in enumerate(("video", "audio")):
                        if key not in self.expected:
                            rate = -4
                        elif key in self.outputs.failed:
                            rate = -2
                        elif not self.outputs.backend.enabled[i]:
                            rate = -1
                        elif desk is None or now - desk[0] > 6:
                            rate = -3
                        else:
                            rate = min(999, max(0, round((delivered[key] - desk[1][key]) / (now - desk[0]))))
                        rates.append(str(rate))
                    desk = now, delivered
                    await ws.send_str("desk:" + ",".join(rates))
                    continue
                if self.remote.mode in BUTTONS:
                    if msg.type != WSMsgType.BINARY or self.remote.owner is None:
                        return await close(ws, 1008)
                    try:
                        self.remote.dispatch(msg.data)
                        if self.input_request and msg.data[0] != 4:
                            await self.input_request.drain()
                    except ValueError:
                        return await close(ws, 1007)
                    except Exception:
                        return await close(ws, 1011)
                    await ws.send_str("buttons:sent")
                    continue
                if msg.type == WSMsgType.TEXT and msg.data in (
                        "keys:request", "remote:request", "slides:request", "media:request"):
                    mode = msg.data.split(":")[0]
                    if mode in BUTTONS and (not self.invitations or self.expected):
                        return await close(ws, 1008)
                    if (not first_payload or self.game.requested or self.tablet.requested
                            or self.display_id or not self.remote.ask(mode)):
                        await ws.send_str(mode + ":off")
                        return await close(ws, 1008)
                    if self.native_input:
                        self.request_input(mode, self.remote, ws)
                    first_payload = False
                    continue
                if self.tablet.requested:
                    if msg.type != WSMsgType.BINARY or self.tablet.owner is None:
                        return await close(ws, 1008)
                    try:
                        self.tablet.dispatch(msg.data, expire_game)
                    except ValueError:
                        return await close(ws, 1007)
                    except Exception:
                        return await close(ws, 1011)
                    continue
                if msg.type == WSMsgType.TEXT and msg.data == "tablet:request":
                    if (not first_payload or self.game.requested or self.display_id
                            or not self.tablet.request()):
                        await ws.send_str("tablet:off")
                        return await close(ws, 1008)
                    if self.native_input:
                        self.request_input("tablet", self.tablet, ws)
                    first_payload = False
                    continue
                if self.speaker and self.speaker.phase:
                    # Speaker sessions are receive-only. Heartbeats are handled above.
                    return await close(ws, 1008)
                if msg.type == WSMsgType.TEXT and msg.data == "speaker:request":
                    if (not first_payload or self.game.requested or self.display_id
                            or not self.speaker or not self.speaker.request()):
                        await ws.send_str("speaker:off")
                        return await close(ws, 1008)
                    first_payload = False
                    continue
                if self.game.requested:
                    if msg.type != WSMsgType.BINARY or self.game.owner is None:
                        return await close(ws, 1008)
                    try:
                        self.game.dispatch(msg.data, expire_game)
                    except ValueError:
                        return await close(ws, 1007)
                    except Exception:
                        return await close(ws, 1011)
                    continue
                if msg.type == WSMsgType.TEXT and msg.data == "game:request":
                    if not first_payload or self.display_id or not self.game.request():
                        await ws.send_str("game:off")
                        return await close(ws, 1008)
                    if self.native_input:
                        self.request_input("game", self.game, ws)
                    first_payload = False
                    self.publish(None)
                    continue
                if self.display_id:
                    if (msg.type == WSMsgType.TEXT and msg.data.startswith("display:answer:v=0")
                            and self.presenter is not None and not self.answered and len(msg.data) < 65536):
                        self.answered = True
                        await self.presenter.send_json({"answer": msg.data.removeprefix("display:answer:"),
                                                        "displayId": self.display_id})
                        continue
                    return await close(ws, 1008)
                if msg.type == WSMsgType.TEXT and msg.data == "display:request":
                    if not self.display_enabled or not first_payload:
                        await ws.send_str("display:off")
                        return await close(ws, 1008)
                    self.display_id = secrets.token_hex(16)
                    self.publish(None)
                    continue
                first_payload = False
                if msg.type == WSMsgType.TEXT and msg.data == "files:request":
                    if self.files and not self.pad.requested and not self.remote.requested and self.relay is None:
                        self.relay = Relay()
                        self.publish(None)
                        await ws.send_str("files:" + self.relay.tokens[True])
                    else:
                        await ws.send_str("files:off")
                    continue
                if msg.type == WSMsgType.TEXT and msg.data == "touch:request":
                    if self.relay is not None or self.remote.requested:
                        await ws.send_str("touch:off")
                        continue
                    if self.pad.request():
                        if self.native_input:
                            self.request_input("touch", self.pad, ws)
                        self.publish(None)
                    elif not self.pad.requested:
                        await ws.send_str("touch:off")
                    continue
                if msg.type != WSMsgType.BINARY:
                    return await close(ws, 1003)
                if self.remote.requested and msg.data[:1] in (b"\x04", b"\x0b"):
                    if self.remote.owner is None:
                        if self.input_request and self.input_request.phase == "revoked":
                            continue  # Ignore input already in flight while media continues.
                        return await close(ws, 1008)
                    try:
                        self.remote.dispatch(msg.data)
                        if self.input_request and msg.data[0] != 4:
                            await self.input_request.drain()
                    except ValueError:
                        return await close(ws, 1007)
                    except Exception:
                        return await close(ws, 1011)
                    if msg.data[0] == 11:
                        await ws.send_str("keys:sent")
                    continue
                if msg.data[:1] == b"\x04":
                    if self.pad.owner is None:
                        if self.pad.requested:
                            continue  # Late packets after a denial or revocation.
                        return await close(ws, 1008)
                    try:
                        self.pad.dispatch(msg.data)
                    except ValueError:
                        return await close(ws, 1007)
                    except Exception:
                        await self.revoke_pad()
                    continue
                kind, value = await asyncio.to_thread(decode, msg.data)
                if kind in ("audio", "video"):
                    self.arrivals[kind] = time.monotonic()
                if kind == "audio":
                    await self.outputs.audio(value)
                    peak = max(abs(int.from_bytes(value[i:i+2], "little", signed=True))
                               for i in range(0, len(value), 2))
                    self.publish(json.dumps(dict(peak=peak / 32768)))
                elif kind == "off":
                    self.readings.revoke(value)
                    if value in ("motion", "location"):
                        clients = self.location_clients if value == "location" else self.motion_clients
                        self.forward_sensor(clients, None)
                    self.publish(json.dumps(dict(sensorOff=value)))
                elif kind in sensor_state.LIMITS:
                    if not self.readings.put(kind, value):
                        continue
                    if kind in ("motion", "location", "battery"):
                        packet = json.dumps({kind: value})
                        self.publish(packet)
                        if kind == "motion":
                            self.forward_sensor(self.motion_clients, packet)
                        elif kind == "location":
                            self.forward_sensor(self.location_clients, packet)
                else:
                    if video_size and video_size != value.size:
                        return await close(ws, 1007)
                    video_size = self.preview_size = value.size
                    await self.outputs.video(value)
                    self.publish(msg.data[1:])
        except (TimeoutError, ValueError, OSError, Image.DecompressionBombError, RecursionError):
            return await close(ws, 1007)
        finally:
            if self.sender is ws:
                try:
                    await self.stop_tools()
                finally:
                    self.lan_done = self.lan is not None
                    self.sender = None
                    self.rotate()
                    self.publish(None)
        return ws

    async def watch(self, request):
        if len(self.viewers) >= 4:
            raise web.HTTPServiceUnavailable()
        ws = web.WebSocketResponse(heartbeat=10, compress=False, max_msg_size=65536)
        await ws.prepare(request)
        queue = asyncio.Queue(maxsize=16)
        self.viewers.add(queue)

        async def send():
            next_report = 0
            last = self.state()
            await ws.send_str(last)
            while True:
                try:
                    packet = await asyncio.wait_for(queue.get(), 1)
                except TimeoutError:
                    packet = None
                current = self.state()
                if current != last:
                    await ws.send_str(current)
                    last = current
                if (self.sender and isinstance(self.outputs, DeviceQueues)
                        and time.monotonic() >= next_report):
                    next_report = time.monotonic() + 1
                    await ws.send_json({"deviceDrops": self.outputs.drops,
                                        "delivered": self.outputs.delivered,
                                        "measuredAt": time.monotonic(),
                                        "unavailable": sorted(self.outputs.failed)})
                if packet is None:
                    continue
                if isinstance(packet, bytes):
                    await ws.send_bytes(packet)
                else:
                    await ws.send_str(packet)

        task = asyncio.create_task(send())
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT or not self.sender or self.sender.closed:
                    continue
                if msg.data == "stop":
                    await self.sender.close()
                elif msg.data.startswith("display:offer:"):
                    token, _, sdp = msg.data.removeprefix("display:offer:").partition(":")
                    if (token != self.display_id or self.presenter is not None
                            or not sdp.startswith("v=0")):
                        await ws.send_json({"displayError": True})
                        continue
                    self.presenter = ws
                    await self.sender.send_str("display:offer:" + sdp)
                elif msg.data == "game:deny" and self.game.status():
                    self.game.revoke()
                    await self.sender.close()
                elif msg.data.startswith("game:allow:"):
                    try:
                        accepted = self.game.approve(queue, msg.data.removeprefix("game:allow:"))
                    except Exception as exc:
                        print("Gamepad unavailable:", exc)
                        await self.sender.close()
                        continue
                    if accepted:
                        self.publish(None)
                        await self.sender.send_str("game:on")
                elif msg.data == "touch:deny" and self.pad.status():
                    await self.revoke_pad()
                elif msg.data.startswith("touch:allow:"):
                    try:
                        accepted = self.pad.approve(queue, msg.data.removeprefix("touch:allow:"))
                    except Exception as exc:
                        print("Touchpad unavailable:", exc)
                        await self.revoke_pad()
                        continue
                    if accepted:
                        self.publish(None)
                        await self.sender.send_str("touch:on")
        finally:
            self.viewers.discard(queue)
            if self.game.owner is queue and self.sender:
                self.game.revoke()
                await self.sender.close()
            if self.presenter is ws and self.sender:
                await self.sender.close()
            if self.pad.owner is queue:
                await self.revoke_pad()
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        return ws


async def close(ws, code):
    await ws.close(code=code)
    return ws


def app(session, origin, phone, assets=WEB):
    @web.middleware
    async def guard(request, handler):
        if getattr(session, "lan", None) and (session.lan_done or not session.lan.permits(request.remote)):
            raise web.HTTPForbidden()
        if request.host != origin.split("://")[1]:
            raise web.HTTPForbidden()
        if request.path in ("/ws", "/files") and request.headers.get("Origin") != origin:
            raise web.HTTPForbidden()
        return await handler(request)

    site = web.Application(middlewares=[guard])
    side = "phone" if phone else "desktop"

    async def asset(request):
        name = request.path[1:] or side + ".html"
        headers = {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Permissions-Policy": ("display-capture=()" if phone else
                                   "camera=(), microphone=(), geolocation=(), accelerometer=(), gyroscope=()"),
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' blob:; "
                                       "media-src 'self' blob:; frame-ancestors 'none'; "
                                       "base-uri 'none'; form-action 'none'; connect-src 'self' "
                                       + origin.replace("http", "ws", 1),
        }
        return web.Response(body=(assets / name).read_bytes(), headers=headers,
                            content_type={"html": "text/html", "css": "text/css",
                                          "js": "text/javascript"}[name.split(".")[-1]])

    for path in ["/", "/style.css", "/files.js", "/display.js", "/" + side + ".js"] + (["/pcm.js"] if phone else []):
        site.router.add_get(path, asset)
    site.router.add_get("/ws", session.receive if phone else session.watch)

    async def files(request):
        if not session.relay or session.relay.closed:
            raise web.HTTPNotFound()
        return await session.relay.connect(request, phone)

    site.router.add_get("/files", files)
    if not phone:
        async def address_qr(request):
            # Encode only the address and public certificate fingerprint. Never embed the pairing credential.
            import qrcode
            output = io.BytesIO()
            qrcode.make(session.qr_url, box_size=6, border=4).save(output, format="PNG")
            return web.Response(body=output.getvalue(), content_type="image/png", headers={
                "Cache-Control": "no-store", "Cross-Origin-Resource-Policy": "same-origin"})

        site.router.add_get("/address.png", address_qr)
        site.router.add_get("/api/v1/motion", session.subscribe)
        site.router.add_get("/api/v1/location", session.subscribe)
    return site


async def main(args, link=None):
    cable = Cable(args.usb_emulator) if args.usb else None
    if args.ephemeral:
        from identity import temporary_context
        try:
            tls, pem = temporary_context(args.bind, usb=args.usb)
        except (ValueError, OSError) as exc:
            raise SystemExit(str(exc)) from exc
        print("Pair once and enable automatic reconnect on Android." if link else
              "Native QR mode. Rescan after restart. Browsers require a trusted certificate.")
    else:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version = ssl.TLSVersion.TLSv1_2
        try:
            tls.load_cert_chain(args.cert, args.key)
            pem = Path(args.cert).read_text(encoding="ascii")
        except (OSError, ValueError) as exc:
            raise SystemExit(f"Could not load server certificate and key: {exc}") from exc
    setup = []
    if args.system_devices:
        from linux_av import configure
        setup = await asyncio.to_thread(configure, args)
    if args.check:
        if link:
            tether.Trust()
            print("OK    Private USB tether and on-link gateway")
        if cable:
            cable.select()
            print("OK    Authorized Android device")
        from diagnostics import check
        if not check(args, tls, pem) or setup:
            raise SystemExit(1)
        return
    url = f"https://{args.bind}:8443"
    local = "http://127.0.0.1:8765"
    token = os.environ.pop("POCKETBRIDGE_MOTION_TOKEN", None)
    if token and (len(token) < 32 or not token.isascii() or not token.isalnum()):
        raise SystemExit("Use a random alphanumeric motion token of at least 32 characters.")
    from touchpad import Pointer
    pointer = {"desktop": Pointer, "uinput": LinuxPointer}.get(args.touchpad)
    gamepad = {"uinput": LinuxGamepad, "xbox": WindowsGamepad}.get(args.gamepad)
    session = Session(DeviceQueues(Outputs(args.camera, args.mic, args.cable, args.camera_device)), url, token, pointer,
                      args.files, args.display, gamepad)
    location = os.environ.pop("POCKETBRIDGE_LOCATION_TOKEN", None)
    if location and (len(location) < 32 or not location.isascii() or not location.isalnum() or location == token):
        raise SystemExit("Use a separate random alphanumeric location token of at least 32 characters.")
    session.location_token = location
    session.setup = setup
    session.qr_url = pairing_url(url, pem)
    session.lan = getattr(args, "lan", None)
    if link:
        session.transport = "tether"
        session.trust = await asyncio.to_thread(tether.Trust)
        session.qr_url = session.qr_url.replace("/#pb1=", "/#pbt1=")
    if cable:
        session.transport = "usb"
        session.qr_url = session.qr_url.replace("/#pb1=", "/#usb1=")
    runners = []
    panel = getattr(args, "panel", None)
    endpoints = [(args.bind, 8443, tls, url)]
    if panel:
        from phone_speaker import Speaker
        session.speaker = Speaker()
        session.invitations = Invitations()
        # No input backend opens until the GTK user approves its fresh nonce.
        session.pad.factory = LinuxPointer if (os.getenv("XDG_SESSION_TYPE") == "wayland"
                                              or not os.getenv("DISPLAY")) else Pointer
        def open_remote():
            keys = LinuxKeyboard if session.pad.factory is LinuxPointer else XKeyboard
            if keys is LinuxKeyboard and session.remote.mode in BUTTONS:
                return DesktopInput(lambda: LinuxButtons(session.remote.mode), None)
            return DesktopInput(keys, session.pad.factory if session.remote.mode == "remote" else None)
        session.remote.factory = open_remote
        session.native_input = True
        session.game.factory = LinuxGamepad
        session.tablet.factory = LinuxTablet
    else:
        endpoints.append(("127.0.0.1", 8765, None, local))
    try:
        for host, port, context, origin in endpoints:
            runner = web.AppRunner(app(session, origin, context is not None),
                                   access_log=None, shutdown_timeout=2)
            await runner.setup()
            runners.append(runner)
            if session.lan:
                import trusted_lan
                sock = trusted_lan.listener(session.lan)
                try:
                    await web.SockSite(runner, sock, ssl_context=context).start()
                except BaseException:
                    sock.close()
                    raise
            else:
                await web.TCPSite(runner, host, port, ssl_context=context).start()
        if cable:
            cable.open()
            print("USB cable ready. Scan the new QR in the matching Android test app.")
        if panel:
            panel.attach(session)
        else:
            print(f"Open {local} on this computer. Press Ctrl+C to stop.", flush=True)
        if args.open_dashboard:
            import webbrowser
            await asyncio.to_thread(webbrowser.open, local)
        if session.lan:
            await trusted_lan.monitor(session.lan, session)
        elif link:
            await tether.monitor(link, session, args.tether_interface)
        elif cable:
            await cable.monitor()
        else:
            await asyncio.Event().wait()
    finally:
        if cable:
            cable.close()
        if panel:
            panel.attach(None)
            if session.sender:
                await session.sender.close()
        for runner in runners:
            await runner.cleanup()
        await session.outputs.stop()


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    transport = parser.add_mutually_exclusive_group(required=True)
    transport.add_argument("--tether", action="store_true", help="wait for a Linux USB tether and reconnect without ADB")
    transport.add_argument("--tether-interface", metavar="NAME", help="watch one specific Linux tether interface")
    transport.add_argument("--protect-tether", action="store_true", help="move the saved phone pairing into the login keyring")
    transport.add_argument("--forget-tether", action="store_true", help="forget the trusted phone while the receiver is stopped")
    transport.add_argument("--trusted-interface", help=argparse.SUPPRESS)
    parser.add_argument("--trusted-address", help=argparse.SUPPRESS)
    transport.add_argument("--bind", type=ipaddress.IPv4Address)
    transport.add_argument("--usb", action="store_true", help="Android over authorized USB debugging, loopback only")
    transport.add_argument("--usb-emulator", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--cert")
    parser.add_argument("--key")
    parser.add_argument("--ephemeral", action="store_true", help="temporary certificate for native QR pairing")
    parser.add_argument("--check", action="store_true", help="check setup and exit before serving")
    parser.add_argument("--open-dashboard", action="store_true", help="open the local dashboard on startup")
    parser.add_argument("--display", action="store_true", help="allow phone requests for PC display or audio")
    parser.add_argument("--gamepad", choices=["uinput", "xbox"], help="allow virtual gamepad requests")
    parser.add_argument("--files", action="store_true", help="allow browser file offers")
    parser.add_argument("--touchpad", choices=["desktop", "uinput"], help="allow local touchpad requests")
    parser.add_argument("--system-devices", action="store_true",
                        help="Linux: use the PocketBridge loopback camera and user audio server when available")
    parser.add_argument("--camera", action="store_true", help="feed an installed virtual camera")
    parser.add_argument("--camera-device", help="select a specific virtual camera with --camera")
    audio = parser.add_mutually_exclusive_group()
    audio.add_argument("--cable", type=int, help="virtual cable playback device ID (sounddevice)")
    audio.add_argument("--mic", action="store_true", help="create a Linux Pulse-compatible source")
    parser.add_argument("--desktop-fd", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if (bool(args.trusted_interface) != bool(args.trusted_address) or
            (args.trusted_interface and args.desktop_fd is None)):
        parser.error("Local pairing requires a selected desktop adapter and address")
    if args.desktop_fd is not None:
        if (not sys.platform.startswith("linux") or not (args.tether or args.tether_interface or args.trusted_interface)
                or args.open_dashboard or args.check or args.touchpad or args.gamepad):
            parser.error("The private desktop channel requires Linux tether or trusted local mode")
    if args.system_devices:
        if not sys.platform.startswith("linux"):
            parser.error("--system-devices is for Linux")
        if args.camera or args.mic or args.cable is not None or args.camera_device:
            parser.error("Choose --system-devices or individual output flags")
    if args.camera_device and not args.camera:
        parser.error("--camera-device requires --camera")
    if args.trusted_interface or args.tether or args.tether_interface or args.forget_tether or args.protect_tether:
        if args.files or args.display or args.cert or args.key:
            parser.error("Tether mode uses native Android pairing with a temporary certificate")
        args.ephemeral = True
        try:
            if args.desktop_fd is not None:
                from desktop_link import run
                asyncio.run(run(args, main))
            else:
                asyncio.run(tether.serve(args, main))
        except (OSError, ValueError) as error:
            raise SystemExit(str(error)) from None
        except KeyboardInterrupt:
            pass
        return
    if args.usb or args.usb_emulator:
        args.usb = args.ephemeral = True
        args.bind = ipaddress.IPv4Address("127.0.0.1")
        if args.files or args.display:
            parser.error("File and display modes require browser pairing over the local network")
    if args.ephemeral and (args.cert or args.key):
        parser.error("--ephemeral cannot be used with --cert or --key")
    if not args.ephemeral and not (args.cert and args.key):
        parser.error("pass both --cert and --key or choose --ephemeral")
    if args.bind.is_unspecified or args.bind.is_multicast or not args.bind.is_private:
        parser.error("choose the PC's private tether or LAN IPv4 address")
    args.bind = str(args.bind)
    try:
        asyncio.run(main(args))
    except CableError as exc:
        raise SystemExit(str(exc)) from exc
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    cli()
