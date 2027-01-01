import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pairing_store import PairingStore, forget, _call, PREFIX


@unittest.skipUnless(sys.platform == "linux", "Linux keyring")
class SavedPhone(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "tether.key"
        self.store = PairingStore(self.path)
        self.key = b"a" * 64
        self.store.replace(self.key)

    def test_no_secrets_in_command_arguments(self):
        with patch("pairing_store.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, b"")
            _call("store", b"1" * 32, self.key)
            self.assertNotIn(self.key.decode(), str(run.call_args.args))
            self.assertEqual(run.call_args.kwargs["input"], self.key)

    def test_verification_failure_retains_old_pairing(self):
        with patch("pairing_store._call", side_effect=[b"", b"", b""]) as call:
            with self.assertRaises(OSError):
                self.store.protect()
            self.assertEqual(call.call_args.args[0], "clear")
        self.assertEqual(self.path.read_bytes(), self.key)

    def test_marker_never_silently_downgrades(self):
        with patch("pairing_store._call", side_effect=[b"", self.key]):
            self.store.protect()
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        marker = self.path.read_bytes()
        self.assertTrue(marker.startswith(PREFIX))
        with patch("pairing_store._call", side_effect=OSError("locked")):
            with self.assertRaises(OSError):
                PairingStore(self.path)
            with self.assertRaises(OSError):
                self.store.replace(b"b" * 64)
            with self.assertRaises(OSError):
                forget(self.path)
        self.assertEqual(self.path.read_bytes(), marker)
        self.assertEqual(self.store.key, self.key)

    @unittest.skipUnless(os.getenv("PB_DISPOSABLE_KEYRING") == "1", "Needs isolated Secret Service")
    def test_real_keyring(self):
        try:
            self.store.protect()
            self.assertTrue(self.path.read_bytes().startswith(PREFIX))
            self.assertTrue(PairingStore(self.path).key == self.key)
            self.store.replace(b"c" * 64)
            self.assertTrue(PairingStore(self.path).key == b"c" * 64)
        finally:
            forget(self.path)
        self.assertFalse(self.path.exists())
        with self.assertRaises(OSError):
            _call("lookup", self.store.item)
