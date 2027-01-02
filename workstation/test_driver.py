import io
import struct
import unittest
from PIL import Image
from workstation.driver import read_block


class Framing(unittest.TestCase):
    def test_pcm_is_exactly_20ms(self):
        data = bytes(1920)
        self.assertEqual(read_block(io.BytesIO(struct.pack(">I",1920)+data), False), data)
        for packet in (b"\x00", struct.pack(">I", 1920)+b"bad", struct.pack(">I", 65536)):
            with self.assertRaises(ValueError):
                read_block(io.BytesIO(packet), False)

    def test_image_limit(self):
        for width in (1280, 1921):
            raw = io.BytesIO()
            Image.new("RGB",(width,720),"red").save(raw,"JPEG")
            stream = io.BytesIO(struct.pack(">I", len(raw.getvalue())) + raw.getvalue())
            if width > 1920:
                with self.assertRaises(ValueError):
                    read_block(stream, True)
            else:
                self.assertEqual(read_block(stream, True).size, (width,720))

    def test_end_of_session(self):
        self.assertIsNone(read_block(io.BytesIO(), True))
