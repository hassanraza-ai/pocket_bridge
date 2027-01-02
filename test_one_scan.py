import unittest
from unittest.mock import AsyncMock, Mock

from aiohttp import WSMsgType
from aiohttp.test_utils import TestClient, TestServer

from bridge import Session, app
from one_scan import Invitations
from test_bridge import PHONE, headers


class OneScan(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.session = Session(AsyncMock(), PHONE)
        self.invite = self.session.invitations = Invitations()
        self.client = TestClient(TestServer(app(self.session, PHONE, True)))
        self.addAsyncCleanup(self.client.close)
        await self.client.start_server()

    async def send(self, text):
        ws = await self.client.ws_connect("/ws", headers=headers(PHONE))
        await ws.send_str(text)
        return ws

    async def rejected(self, ws):
        msg = await ws.receive(timeout=2)
        self.assertEqual((msg.type, msg.data), (WSMsgType.CLOSE, 4001))

    async def scan(self, prefix=""):
        ws = await self.send(prefix + "scan:" + self.invite.token)
        reply = await ws.receive_str(timeout=2)
        self.assertEqual(reply, "compare:" + self.invite.number)
        self.assertRegex(reply, r"^compare:[0-9]{6}$")
        self.assertIsNone(self.session.sender)
        return ws

    async def test_consent_and_replay(self):
        token = self.invite.token
        self.assertEqual(self.invite.payload(PHONE).splitlines(), ["PBSCAN1", token, PHONE])
        ws = await self.scan()
        await self.rejected(await self.send("scan:bad"))
        self.assertFalse(self.invite.decide("wrong", True))
        self.assertTrue(self.invite.decide(self.invite.ticket, True))
        self.assertFalse(self.invite.decide(self.invite.ticket, True))
        self.assertEqual(await ws.receive_str(timeout=2), "ready")
        await ws.send_str("call:audio")
        await ws.send_bytes(bytes([6, 81, 1]))
        await ws.send_str("ping")
        self.assertEqual(await ws.receive_str(timeout=2), "pong")
        self.assertEqual(self.session.expected, ("audio",))
        self.assertEqual(self.session.arrivals, {})
        await ws.close()
        await self.rejected(await self.send("scan:" + token))
        self.assertFalse(self.session.expected)

    async def test_decline_timeout_competing_phone_and_early_data(self):
        ws = await self.scan()
        stale = self.invite.ticket
        self.invite.decide(stale, False)
        await self.rejected(ws)
        self.assertEqual(self.invite.reason, "declined")
        ws = await self.scan()
        self.assertFalse(self.invite.decide(stale, True))
        await self.rejected(await self.send("scan:" + self.invite.token))
        await self.rejected(ws)
        self.assertEqual(self.invite.reason, "conflict")
        ws = await self.scan()
        await ws.send_bytes(bytes([6, 81, 1]))
        await self.rejected(ws)
        self.assertFalse(self.session.readings.last)
        self.invite.deadline = 0
        await self.rejected(await self.send("scan:" + self.invite.token))
        self.invite.now = lambda: 0  # Coarse clock preceding the timer callback.
        self.invite.wait_seconds = .1
        await self.rejected(await self.scan())
        self.assertEqual(self.invite.reason, "expired")

    async def test_enroll_only_with_approval(self):
        trust = self.session.trust = Mock()
        trust.enroll.return_value = "a" * 64
        ws = await self.scan("enroll:")
        self.assertTrue(self.invite.save)
        trust.enroll.assert_not_called()
        self.invite.decide(self.invite.ticket, True)
        self.assertEqual(await ws.receive_str(timeout=2), "remembered:" + "a" * 64)
        self.assertEqual(await ws.receive_str(timeout=2), "ready")
        trust.enroll.assert_called_once()
        await ws.close()

    async def test_manual_only_when_selected(self):
        await self.rejected(await self.send(self.session.code))
        self.invite.reset(manual=True)
        await self.rejected(await self.send("scan:" + self.invite.token))
        self.assertEqual(self.invite.payload(PHONE), PHONE)
        ws = await self.send(self.session.code)
        self.assertEqual(await ws.receive_str(timeout=2), "ready")
        await ws.close()

    async def open_native(self):
        self.session.native_input = True
        ws = await self.scan()
        self.assertTrue(self.invite.decide(self.invite.ticket, True))
        self.assertEqual(await ws.receive_str(timeout=2), "ready")
        return ws

    async def test_switch_touchpad_gamepad_and_audio_without_new_pair(self):
        phone = self.session
        phone.pad.factory = Mock()
        phone.game.factory = Mock()
        ws = await self.open_native()
        identity = phone.sender
        await ws.send_str("touch:request")
        await ws.send_str("input:check")
        self.assertEqual(await ws.receive_str(timeout=2), "input:pending")
        grant = phone.input_request
        old = phone.pad.nonce
        grant.decide(self, "touch", old, True)
        self.assertEqual(await ws.receive_str(timeout=2), "input:opening")
        self.assertEqual(await ws.receive_str(timeout=2), "touch:on")
        await ws.send_bytes(bytes([4, 0, 3, 1]))
        await ws.send_str("session:idle")
        self.assertEqual(await ws.receive_str(timeout=2), "session:idle")
        phone.pad.factory.return_value.close.assert_called_once()
        self.assertIsNone(phone.pad.status())
        self.assertTrue(phone.standby)
        self.assertIs(phone.sender, identity)
        stranger = await self.send("scan:" + self.invite.token)
        refusal = await stranger.receive(timeout=2)
        self.assertEqual((refusal.type, refusal.data), (WSMsgType.CLOSE, 1008))
        await ws.send_str("start")
        await ws.send_str("game:request")
        await ws.send_str("ping")
        self.assertEqual(await ws.receive_str(timeout=2), "pong")
        self.assertFalse(phone.game.approve(self, old))
        phone.input_request.decide(self, "game", phone.game.nonce, True)
        self.assertEqual(await ws.receive_str(timeout=2), "game:on")
        await ws.send_bytes(bytes([7, 1, 5, 3]))
        await ws.send_str("session:idle")
        self.assertEqual(await ws.receive_str(timeout=2), "session:idle")
        phone.game.factory.return_value.apply.assert_called_with(0, 0, 0)
        phone.game.factory.return_value.close.assert_called_once()
        self.assertIsNone(phone.game.deadline)
        await ws.send_str("start")
        await ws.send_str("call:audio")
        await ws.send_str("ping")
        self.assertEqual(await ws.receive_str(timeout=2), "pong")
        self.assertIs(phone.sender, identity)
        self.assertEqual(phone.expected, ("audio",))
        self.assertIsNone(phone.idle_until)
        await ws.close()

    async def test_idle_refuses_data(self):
        ws = await self.open_native()
        await ws.send_str("session:idle")
        self.assertEqual(await ws.receive_str(timeout=2), "session:idle")
        await ws.send_bytes(bytes([6, 54, 1]))
        msg = await ws.receive(timeout=2)
        self.assertEqual((msg.type, msg.data), (WSMsgType.CLOSE, 1008))
        self.assertFalse(self.session.readings.last)
        await ws.close()

    async def test_ping_cannot_extend_idle_deadline(self):
        ws = await self.open_native()
        await ws.send_str("session:idle")
        self.assertEqual(await ws.receive_str(timeout=2), "session:idle")
        self.assertEqual(self.session.idle_timeout, 1800)
        self.session.idle_until = 0
        await ws.send_str("ping")
        msg = await ws.receive(timeout=2)
        self.assertEqual((msg.type, msg.data), (WSMsgType.CLOSE, 4002))
        await ws.close()

    async def test_controls_reused_only_for_the_same_kind_on_this_connection(self):
        s = self.session
        s.remote.factory = Mock()
        s.tablet.factory = Mock()
        ws = await self.open_native()
        for index, kind in enumerate(("remote", "tablet", "remote", "tablet")):
            if index:
                await ws.send_str("start")
            await ws.send_str(kind + ":request")
            if index < 2:
                await ws.send_str("input:check")
                self.assertEqual(await ws.receive_str(timeout=2), "input:pending")
                req = s.input_request
                req.decide(self, kind, req.grant.nonce, True)
                self.assertEqual(await ws.receive_str(timeout=2), "input:opening")
            self.assertEqual(await ws.receive_str(timeout=2), kind + ":on")
            self.assertEqual(s.input_request.reused, index >= 2)
            await ws.send_str("session:idle")
            self.assertEqual(await ws.receive_str(timeout=2), "session:idle")
        self.assertEqual(set(s.approvals), {"remote", "tablet"})
        s.clear_approvals()
        await ws.send_str("start")
        await ws.send_str("tablet:request")
        await ws.send_str("input:check")
        self.assertEqual(await ws.receive_str(timeout=2), "input:pending")
        s.input_request.decide(self, "tablet", s.tablet.nonce, False)
        self.assertEqual(await ws.receive_str(timeout=2), "input:declined")
        self.assertFalse(s.approvals)
        await ws.close()
