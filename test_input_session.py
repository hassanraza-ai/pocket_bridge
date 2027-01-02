import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch

from input_session import InputSession
from portal_input import MASK, Portal
from remote_input import Remote


class ApprovalTests(unittest.IsolatedAsyncioTestCase):
    def begin(self, **kwargs):
        self.ws = Mock(closed=False, send_str=AsyncMock())
        self.device = Mock()
        self.remote = Remote(Mock(return_value=self.device))
        self.assertTrue(self.remote.ask("remote"))
        self.token = self.remote.nonce
        self.session = InputSession("remote", self.remote, self.ws, **kwargs)
        self.addCleanup(self.session.timer.cancel)

    async def test_only_fresh_matching_click_and_check_recovers_missed_confirmation(self):
        self.begin()
        s = self.session
        await s.sync()
        s.decide(self, "keys", self.token, True)
        s.decide(self, "remote", "bad", True)
        self.assertEqual(s.report()["permission"], self.token)
        self.remote.factory.assert_not_called()
        s.decide(self, "remote", self.token, True)
        s.decide(self, "remote", self.token, True)
        self.assertEqual(s.phase, "opening")
        await s.task
        await s.sync()
        self.assertEqual([a.args[0] for a in self.ws.send_str.await_args_list],
                         ["input:pending", "input:opening", "remote:on", "input:active"])
        self.remote.factory.assert_called_once()
        self.remote.dispatch(bytes([4, 0, 2, 1]))
        self.remote.dispatch(bytes([11, 1]))
        self.device.apply.assert_called_once_with(0, 2, 1)
        self.device.keyboard.type_keys.assert_called_once_with([("Enter", False)])
        s.finish("closed")
        self.device.close.assert_called_once()
        self.assertIsNone(self.remote.owner)

    async def test_decline_expiry_failure_are_terminal(self):
        for reason in ("declined", "expired", "unavailable"):
            self.begin(timeout=0 if reason == "expired" else 10)
            s = self.session
            await s.sync()
            self.remote.factory.side_effect = PermissionError()
            s.decide(self, "remote", self.token, reason != "declined")
            if s.task:
                await s.task
            await asyncio.sleep(0)
            self.assertEqual(s.phase, reason)
            self.assertIsNone(self.remote.owner)
            self.assertIsNone(self.remote.nonce)
            self.ws.send_str.assert_awaited_with("input:" + reason)
            s.decide(self, "remote", self.token, True)
            self.assertEqual(s.phase, reason)

    async def test_stop_cancels_system_dialog(self):
        device = Mock(open=AsyncMock(side_effect=lambda: None))
        device.open.side_effect = asyncio.Event().wait
        with patch("input_session.os.access", return_value=False):
            self.begin(kernel=True, portal=Mock(return_value=device))
        s = self.session
        s.decide(self, "remote", self.token, True)
        await asyncio.sleep(0)
        s.finish("closed")
        await asyncio.gather(s.task, return_exceptions=True)
        device.close.assert_called_once()
        self.assertIsNone(self.remote.owner)
        self.ws.send_str.assert_not_awaited()

    async def test_portal_order_and_scoping(self):
        self.assertEqual(MASK, dict(remote=3, touch=2, keys=1, media=1, slides=1))
        portal = Portal("remote", Mock())
        portal.call = AsyncMock()
        portal.task = asyncio.create_task(portal.deliver())
        portal.apply(0, 2, 3)
        portal.type_keys([("Enter", False)])
        await portal.drain()
        self.assertEqual([c.args[1] for c in portal.call.await_args_list],
                         ["NotifyPointerMotion", "NotifyKeyboardKeysym", "NotifyKeyboardKeysym"])
        portal.lost()
        portal.disconnected.assert_called_once()
        with self.assertRaises(ValueError):
            Portal("keys", None).apply(0, 2, 3)
        with self.assertRaises(ValueError):
            Portal("touch", None).type_keys([("a", False)])
