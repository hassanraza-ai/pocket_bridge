import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, Mock, patch

from aiohttp import WSMsgType

from bridge import Session
from tether import Trust


class Reconnect(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = Session(AsyncMock(), "https://192.168.42.10:8443")
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.session.trust = Trust(Path(folder.name) / "tether.key")
        self.session.trust.key = secrets.token_hex(32).encode()
        self.session.qr_url = self.session.phone_url + "/#pbt1=" + "b" * 64

    def proof(self):
        s = self.session
        return "auto:" + s.trust.tag(f"join|{s.qr_url}|{s.nonce}")

    async def exchange(self, *messages):
        ws = AsyncMock()
        ws.receive.side_effect = [
            Mock(type=WSMsgType.TEXT if isinstance(data, str) else WSMsgType.BINARY, data=data)
            for data in messages
        ] + [Mock(type=WSMsgType.CLOSE)]
        with patch("bridge.web.WebSocketResponse", return_value=ws):
            await self.session.receive(Mock())
        return ws

    async def test_reconnect_is_one_use_and_standby_rejects_readings(self):
        credential = self.proof()
        first = await self.exchange(credential, "ping", b"\x06\x52\x01")
        self.assertEqual([c.args[0] for c in first.send_str.await_args_list], ["ready", "pong"])
        first.close.assert_awaited_once_with(code=1008)
        self.assertNotEqual(self.proof(), credential)
        replay = await self.exchange(credential)
        replay.close.assert_awaited_once_with(code=1008)
        replay.send_str.assert_not_awaited()

    async def test_start_required_and_new_pin_invalidates_previous_proof(self):
        stale = self.proof()
        self.session.qr_url = self.session.qr_url[:-1] + "c"
        rejected = await self.exchange(stale)
        rejected.send_str.assert_not_awaited()
        with patch.object(self.session, "publish") as publish:
            ws = await self.exchange(self.proof(), "start", b"\x06\x52\x01")
        ws.send_str.assert_awaited_once_with("ready")
        publish.assert_any_call('{"battery": [82, true]}')
        self.assertIsNone(self.session.sender)

    async def test_ten_reconnects_require_fresh_challenges_and_user_start(self):
        used = set()
        for n in range(10):
            self.session.qr_url = f"https://192.168.42.{10+n}:8443/#pbt1=" + secrets.token_hex(32)
            credential = self.proof()
            self.assertNotIn(credential, used)
            used.add(credential)
            with patch.object(self.session, "publish") as publish:
                ws = await self.exchange(credential, "ping", "start", b"\x06\x52\x01")
                self.assertEqual([c.args[0] for c in ws.send_str.await_args_list], ["ready", "pong"])
                publish.assert_any_call('{"battery": [82, true]}')
            self.assertIsNone(self.session.sender)
            replay = await self.exchange(credential)
            replay.send_str.assert_not_awaited()
            replay.close.assert_awaited_once_with(code=1008)
