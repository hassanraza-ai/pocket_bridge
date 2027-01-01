import asyncio
import struct
import unittest
from unittest.mock import AsyncMock, Mock, patch
import threading

from desktop_link import Panel
from gamepad import Gamepad
from tablet import Tablet
from touchpad import Touchpad
from phone_speaker import Speaker


class InputSafety(unittest.IsolatedAsyncioTestCase):
    async def test_expiry_releases_pressed_pen(self):
        device = Mock()
        pen = Tablet(lambda: device)
        packet = struct.pack("!BBHHH", 9, 1, 224, 993, 179)
        with self.assertRaises(ValueError):
            pen.dispatch(packet, pen.revoke)
        self.assertTrue(pen.request())
        token = pen.status()
        self.assertFalse(pen.approve(self, "expired"))
        self.assertTrue(pen.approve(self, token))
        self.assertFalse(pen.approve(self, token))
        pen.dispatch(packet, pen.revoke)
        device.apply.assert_called_with(1, 224, 993, 179)
        await asyncio.sleep(.58)
        device.apply.assert_called_with(0, 224, 993, 0)
        device.close.assert_called_once()
        self.assertIsNone(pen.status())

    async def test_invalid_pen_input_and_rapid_reports(self):
        device = Mock()
        pen = Tablet(lambda: device)
        pen.request()
        pen.approve(self, pen.status())
        for packet in [b"", *[struct.pack("!BBHHH", *args) for args in [
            (8,1,1,1,1), (9,2,1,1,1), (9,1,32768,0,1), (9,0,0,0,1), (9,1,1,2,1024)]]]:
            with self.assertRaises(ValueError):
                pen.dispatch(packet, pen.revoke)
        device.apply.assert_not_called()
        for _ in range(150):
            pen.dispatch(bytes([9, 1, 0, 0, 0, 0, 0, 1]), pen.revoke)
        with self.assertRaises(ValueError):
            pen.dispatch(bytes([9, 1, 0, 0, 0, 0, 0, 1]), pen.revoke)
        pen.revoke()

    async def test_panel_checks_kind_and_one_time_nonce(self):
        for key in ("touch", "game", "tablet"):
            panel = Panel()
            sender = AsyncMock()
            sender.closed = False
            session = Mock(sender=sender, pad=Touchpad(Mock), game=Gamepad(Mock), tablet=Tablet(Mock))
            panel.session = session
            grant = {"touch": session.pad, "game": session.game, "tablet": session.tablet}[key]
            grant.request()
            token = grant.status()
            reader = asyncio.StreamReader()
            for name, credential in [("wrong", token), (key, "wrong"), (key, token), (key, token)]:
                reader.feed_data(f"allow-input {name} {credential}\n".encode())
            reader.feed_eof()
            await panel.commands(reader)
            sender.send_str.assert_awaited_once_with(key + ":on")
            self.assertEqual(grant.status(), "active")
            grant.revoke()

    async def test_speaker_cannot_be_enabled_by_old_window_action(self):
        route = Speaker()
        route.request()
        token = route.ticket
        await route.stop()
        route.request()
        ws = AsyncMock()
        ws.closed = False
        self.assertFalse(route.approve(token, ws))
        self.assertIsNone(route.task)
        await route.stop()

    async def test_disconnect_during_audio_setup(self):
        entered, resume = threading.Event(), threading.Event()
        def open_slowly():
            entered.set()
            resume.wait(3)
        with patch("phone_speaker.Output") as output:
            backend = output.return_value
            backend.open.side_effect = open_slowly
            route = Speaker()
            route.request()
            ws = AsyncMock()
            ws.closed = False
            self.assertTrue(route.approve(route.ticket, ws))
            self.assertTrue(await asyncio.to_thread(entered.wait, 2))
            stopping = asyncio.create_task(route.stop())
            for _ in range(100):
                if route.closing:
                    break
                await asyncio.sleep(.005)
            self.assertTrue(route.closing)
            second = asyncio.create_task(route.stop())
            await asyncio.sleep(0)
            resume.set()
            await asyncio.wait_for(asyncio.gather(stopping, second), 3)
            backend.close.assert_called_once()
            ws.send_str.assert_not_awaited()
            self.assertIsNone(route.phase)
