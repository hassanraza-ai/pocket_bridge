import asyncio
import unittest
from unittest.mock import Mock, patch

from second_screen import DisplayError, Extension, SwayDisplay


class FakePhone:
    closed = False

    def __init__(self):
        self.packets = asyncio.Queue()

    async def send_bytes(self, data):
        await self.packets.put(data)

    async def send_str(self, text):
        await self.packets.put(text)


class FrameFlow(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.phone = FakePhone()
        self.output = Mock()
        self.output.frame.return_value = b"page"
        self.link = Extension(self.phone, self.output)
        self.addAsyncCleanup(self.link.stop)

    async def packet(self):
        return await asyncio.wait_for(self.phone.packets.get(), 2)

    async def test_consent_capacity_and_stop(self):
        ext = self.link
        self.assertFalse(ext.approve("wrong", "wide"))
        self.assertFalse(ext.approve(ext.ticket, "external"))
        self.output.open.assert_not_called()
        ticket = ext.ticket
        self.assertTrue(ext.approve(ticket, "compact"))
        self.assertFalse(ext.approve(ticket, "wide"))
        self.assertEqual(await self.packet(), bytes([12, 0, 0, 0, 1]) + b"page")
        await asyncio.sleep(.15)
        self.output.frame.assert_called_once()
        self.assertFalse(ext.acknowledge("screen:ack:2"))
        self.assertTrue(ext.acknowledge("screen:ack:1"))
        self.assertFalse(ext.acknowledge("screen:ack:1"))
        self.assertEqual((await self.packet())[4], 2)
        await ext.stop()
        self.output.close.assert_called_once()

    async def test_timeout_and_cleanup(self):
        ext = self.link
        ext.timeout = .15
        self.assertTrue(ext.approve(ext.ticket, "portrait"))
        await self.packet()
        self.assertEqual(await self.packet(), "screen:off")
        await ext.stop()
        self.output.close.assert_called_once()
        self.assertFalse(ext.acknowledge("screen:ack:1"))

    async def test_expiry(self):
        self.link.deadline = 0
        self.assertFalse(self.link.approve(self.link.ticket, "wide"))
        self.output.open.assert_not_called()

    async def test_failed_configuration(self):
        self.output.open.side_effect = DisplayError()
        self.link.approve(self.link.ticket, "wide")
        self.assertEqual(await self.packet(), "screen:off")
        await self.link.stop()
        self.output.close.assert_called_once()
        self.output.frame.assert_not_called()


class Isolation(unittest.TestCase):
    @patch("second_screen.command")
    @patch("second_screen.outputs")
    @patch("second_screen.jpeg")
    def test_output_replaced(self, capture, outputs, command):
        display = SwayDisplay()
        display.name, display.node = "HEADLESS-2", 4
        outputs.return_value = {display.name: dict(id=8, active=True)}
        with self.assertRaises(DisplayError):
            display.frame()
        capture.assert_not_called()
        outputs.return_value = {display.name: dict(id=8)}
        with self.assertRaises(DisplayError):
            display.close()
        command.assert_not_called()
