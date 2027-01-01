from pathlib import Path
import json
from tempfile import TemporaryDirectory
import unittest

from distribution.test_manifest import create


class ManifestTest(unittest.TestCase):
    def test_missing_invalid_then_complete(self):
        with TemporaryDirectory() as path:
            directory = Path(path)
            with self.assertRaises(ValueError):
                create(directory, "main", "42")
            revision = "a" * 40
            with self.assertRaises(ValueError):
                create(directory, revision, "42")
            for package in ("android.apk", "linux-x86_64.deb"):
                (directory / ("PocketBridge-USB-test-" + package)).write_bytes(b"abc")
            create(directory, revision, "42")
            manifest = (directory / "TEST-MANIFEST.json").read_bytes()
            record = json.loads(manifest)
            self.assertEqual(record["revision"], revision)
            self.assertEqual(len(record["packages"]), 2)
            for entry in record["packages"].values():
                self.assertEqual(entry["bytes"], 3)
                self.assertEqual(entry["sha256"], "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
            create(directory, revision, "42")
            self.assertEqual((directory / "TEST-MANIFEST.json").read_bytes(), manifest)
