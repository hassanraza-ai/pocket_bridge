import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from parcel import CHUNK, LIMIT, Parcel, metadata


class Transfer(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ws = AsyncMock()
        self.session = Parcel(self.ws)
        self.addAsyncCleanup(self.session.stop)

    async def local(self, action, value="", ticket=None):
        await self.session.local(dict(action=action, value=value, ticket=ticket or self.session.ticket))

    async def offer(self, data, kind="file"):
        item = metadata(kind, "Text" if kind == "text" else "sample.bin", len(data))
        await self.session.receive("parcel:offer:" + json.dumps(item))

    def test_names_and_limits(self):
        for name in ("../secret", "folder/data", "x\ny", ".hidden", "foo\\bar", "device:stream", "a\u202eb"):
            with self.assertRaises(ValueError):
                metadata("file", name, 123)
        for size in (True, -1, LIMIT+1, 1.0):
            with self.assertRaises(ValueError):
                metadata("file", "item", size)
        with self.assertRaises(ValueError):
            metadata("text", "Text", 4097)
        self.assertEqual(metadata("file", "empty", 0)["size"], 0)

    async def test_approval_before_data_and_rejection(self):
        await self.offer(b"demo", "text")
        await self.local("accept", ticket="stale")
        self.ws.send_str.assert_not_called()
        with self.assertRaises(ValueError):
            await self.session.receive(b"\x0ddemo")
        await self.local("decline")
        self.ws.send_str.assert_awaited_once_with("parcel:declined")
        self.assertIsNone(self.session.text)

    async def test_text_both_directions(self):
        text = "A b\nمكتب"
        data = text.encode()
        await self.local("text", text)
        self.ws.send_bytes.assert_not_called()
        await self.session.receive("parcel:next")
        self.ws.send_bytes.assert_awaited_once_with(b"\x0d" + data)
        await self.session.receive("parcel:next")
        digest = "parcel:digest:" + hashlib.sha256(data).hexdigest()
        self.ws.send_str.assert_awaited_with(digest)
        await self.session.receive("parcel:done")
        await self.session.stop()
        self.session = Parcel(self.ws)
        self.addAsyncCleanup(self.session.stop)
        await self.offer(data, "text")
        await self.local("accept")
        await self.session.receive(b"\x0d" + data)
        self.assertIsNone(self.session.text)
        await self.session.receive(digest)
        self.assertEqual(self.session.text, text)
        await self.session.stop()
        self.assertIsNone(self.session.report()["text"])

    @unittest.skipUnless(sys.platform == "linux", "Linux file adapter")
    async def test_no_overwrite_and_cancel(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "chosen"
            await self.offer(b"x")
            await self.local("accept", str(path))
            await self.session.receive(b"\x0dx")
            path.write_bytes(b"mine")
            with self.assertRaises(FileExistsError):
                await self.session.receive("parcel:digest:" + hashlib.sha256(b"x").hexdigest())
            await self.session.stop()
            self.assertEqual(path.read_bytes(), b"mine")
            self.assertEqual(list(path.parent.iterdir()), [path])

    @unittest.skipUnless(sys.platform == "linux", "Linux file adapter")
    async def test_large_file_and_pause(self):
        with TemporaryDirectory() as folder:
            data = b"a" * (CHUNK*3 + 5)
            path = Path(folder) / "copy"
            await self.offer(data)
            await self.local("accept", str(path))
            await self.local("pause")
            await self.session.receive(b"\x0d" + data[:CHUNK])
            self.assertTrue(self.session.owed)
            await self.local("resume", ticket="old")
            self.assertTrue(self.session.owed)
            await self.local("resume")
            for n in range(CHUNK, len(data), CHUNK):
                await self.session.receive(b"\x0d" + data[n:n+CHUNK])
            self.assertFalse(path.exists())
            await self.session.receive("parcel:digest:" + hashlib.sha256(data).hexdigest())
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            await self.session.stop()
            self.session = Parcel(self.ws)
            self.addAsyncCleanup(self.session.stop)
            await self.local("file", str(path))
            for n in range(0, len(data), CHUNK):
                await self.session.receive("parcel:next")
                self.ws.send_bytes.assert_awaited_with(b"\x0d" + data[n:n+CHUNK])
            await self.session.receive("parcel:next")
            await self.session.receive("parcel:done")

    @unittest.skipUnless(sys.platform == "linux", "Linux file adapter")
    async def test_disk_full_corruption_and_disconnect(self):
        for failure in ("write", "digest", "cancel"):
            with TemporaryDirectory() as folder:
                path = Path(folder) / "file"
                self.session = Parcel(self.ws)
                await self.offer(b"a")
                await self.local("accept", str(path))
                if failure == "write":
                    with patch.object(self.session.stream, "write", side_effect=OSError("disk full")):
                        with self.assertRaises(OSError):
                            await self.session.receive(b"\x0da")
                elif failure == "digest":
                    await self.session.receive(b"\x0da")
                    with self.assertRaises(ValueError):
                        await self.session.receive("parcel:digest:" + "0"*64)
                await self.session.stop()
                self.assertEqual(list(path.parent.iterdir()), [])
