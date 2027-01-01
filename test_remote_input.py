import asyncio
import unittest
from unittest.mock import AsyncMock, Mock

from desktop_link import Panel
from remote_input import Remote, Strokes, parse_keys
from touchpad import Touchpad


class Control(unittest.IsolatedAsyncioTestCase):
    def test_packet_limits(self):
        for packet in [b"", bytes([11]), bytes([11, 0]), bytes([11, 14]), bytes([11, 38]),
                       bytes([11, 1, 1]), bytes([11, 0, 10]), bytes([11, 0, 127]),
                       bytes([11, 0, 250]), bytes([11, 0]) + b"z"*97, bytes([4,2])]:
            with self.assertRaises(ValueError):
                parse_keys(packet)
        self.assertEqual(parse_keys(bytes([11, 33])), [("c", True)])
        self.assertEqual(parse_keys(bytes([11, 1])), [("Enter", False)])

    def test_no_modifier_left_after_error(self):
        keyboard = Strokes()
        keyboard.resolve = Mock(return_value=(31, 11))
        events = []
        def inject(code, down):
            events.append((code, down))
            if code == 31 and down:
                raise OSError()
        keyboard.event = inject
        keyboard.flush = Mock()
        with self.assertRaises(OSError):
            keyboard.type_keys([("a", True)])
        self.assertEqual(events, [(11,True),(31,True),(31,False),(11,False)])
        keyboard.flush.assert_called_once()

    async def test_consent_is_scoped_and_single_use(self):
        panel = Panel()
        backend = Mock()
        remote = Remote(lambda: backend)
        sender = AsyncMock()
        sender.closed = False
        panel.session = Mock(sender=sender, remote=remote, pad=Touchpad(Mock))
        self.assertTrue(remote.ask("keys"))
        text = bytes([11,0]) + b"hello"
        with self.assertRaises(ValueError):
            remote.dispatch(text)
        token = remote.status()
        for kind, ticket in (("remote", token), ("keys", "no"), ("keys", token), ("keys", token)):
            reader = asyncio.StreamReader()
            reader.feed_data(f"allow-input {kind} {ticket}\n".encode())
            reader.feed_eof()
            await panel.commands(reader)
        sender.send_str.assert_awaited_once_with("keys:on")
        with self.assertRaises(ValueError):
            remote.dispatch(bytes([4,2,0,0]))
        remote.dispatch(text)
        backend.keyboard.type_keys.assert_called_once_with(parse_keys(text))
        remote.revoke()
        with self.assertRaises(ValueError):
            remote.dispatch(text)
        remote.reset()
        remote.ask("remote")
        self.assertFalse(remote.approve(panel, token))

    async def test_revoke_and_watchdog(self):
        device = Mock()
        remote = Remote(lambda: device)
        remote.ask("remote")
        remote.approve(self, remote.status())
        remote.dispatch(bytes([4,4,0,0]))
        device.apply.assert_called_with(4,0,0)
        await asyncio.sleep(.57)
        device.apply.assert_called_with(5,0,0)
        remote.dispatch(bytes([4,6,0,0]))
        self.assertFalse(remote.dragging)
        remote.dispatch(bytes([4,4,0,0]))
        remote.revoke()
        device.apply.assert_called_with(5,0,0)
        device.close.assert_called_once()


class LimitedButtons(unittest.TestCase):
    def test_button_grants_are_separate(self):
        from unittest.mock import patch
        for mode, valid, other, key in (("slides", 0, 16, "Page_Down"), ("media", 16, 0, "PlayPause")):
            backend = Mock()
            remote = Remote(lambda: backend)
            self.assertTrue(remote.ask(mode))
            stale = remote.nonce
            with self.assertRaises(ValueError):
                remote.dispatch(bytes([14, valid]))
            self.assertFalse(remote.approve(self, "wrong"))
            self.assertTrue(remote.approve(self, stale))
            for packet in (bytes([14, other]), bytes([14, 99]), bytes([14, valid, 0]), b"\x0b\x00a",
                           bytes([4, 0, 0, 1])):
                with self.assertRaises(ValueError):
                    remote.dispatch(packet)
            with patch("remote_input.time.monotonic", return_value=5):
                remote.dispatch(bytes([14, valid]))
                with self.assertRaises(ValueError):
                    remote.dispatch(bytes([14, valid]))
            backend.keyboard.type_keys.assert_called_once_with([(key, False)])
            remote.revoke()
            self.assertFalse(remote.approve(self, stale))
            with self.assertRaises(ValueError):
                remote.dispatch(bytes([14, valid]))
            backend.close.assert_called_once()
