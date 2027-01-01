"""Exercise the upper and lower native transfer limits without touching disk."""
import hashlib
import io
import json
import unittest
from unittest.mock import AsyncMock

from parcel import CHUNK, LIMIT, TEXT_LIMIT, Parcel, metadata


class TransferBounds(unittest.IsolatedAsyncioTestCase):
    async def test_source_boundaries(self):
        for length in (0, 1, CHUNK - 1, CHUNK, CHUNK + 1, LIMIT):
            with self.subTest(length=length):
                socket = AsyncMock()
                item = Parcel(socket)
                item.stream = io.BytesIO(b"x" * length)
                item.item = metadata("file", "sample.bin", length)
                item.phase = "offered"
                digest = hashlib.sha256()
                for offset in range(0, length, CHUNK):
                    await item.receive("parcel:next")
                    data = b"x" * min(length - offset, CHUNK)
                    digest.update(data)
                    socket.send_bytes.assert_awaited_with(b"\x0d" + data)
                    socket.send_bytes.reset_mock()
                await item.receive("parcel:next")
                socket.send_bytes.assert_not_awaited()
                socket.send_str.assert_awaited_once_with("parcel:digest:" + digest.hexdigest())
                await item.receive("parcel:done")
                self.assertEqual(item.offset, length)
                self.assertIsNone(item.stream)
                self.assertEqual(item.phase, "done")
                await item.stop()

    async def test_source_size_change_is_rejected(self):
        for changed in (b"", b"xy"):
            item = Parcel(AsyncMock())
            item.item = metadata("file", "sample.bin", 1)
            item.stream = io.BytesIO(changed)
            item.phase = "offered"
            with self.assertRaises(ValueError):
                await item.receive("parcel:next")
                await item.receive("parcel:next")
            item.ws.send_str.assert_not_awaited()
            await item.stop()

    async def test_utf8_byte_limit_and_verified_preview(self):
        text = "é" * (TEXT_LIMIT // 2)
        data = text.encode("utf-8")
        item = Parcel(AsyncMock())
        await item.receive("parcel:offer:" + json.dumps(metadata("text", "Text", len(data))))
        await item.local(dict(action="accept", value="", ticket=item.ticket))
        await item.receive(b"\x0d" + data)
        self.assertIsNone(item.report()["text"])
        await item.receive("parcel:digest:" + hashlib.sha256(data).hexdigest())
        self.assertEqual(item.report()["text"], text)
        await item.stop()
        self.assertIsNone(item.report()["text"])
        with self.assertRaises(ValueError):
            metadata("text", "Text", len(data) + 1)
