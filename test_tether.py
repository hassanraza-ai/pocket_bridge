import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tether import Adapter, Trust, candidates


class TetherTest(unittest.TestCase):
    route = "enx42 00000000 012AA8C0 0003 0 0 100 00000000"
    addresses = {"enx42": [("192.168.42.10", "255.255.255.0", 3)]}

    def test_usb_only(self):
        for driver in ("rndis_host", "cdc_ncm", "cdc_ether"):
            self.assertEqual(candidates(self.route, self.addresses, {"enx42": driver}),
                             Adapter("enx42", "192.168.42.10", "192.168.42.1", 3))
        self.assertIsNone(candidates(self.route, self.addresses, {"enx42": "iwlwifi"}))
        self.assertIsNone(candidates(self.route, {}, {"enx42": "rndis_host"}))
        self.assertIsNotNone(candidates(self.route, self.addresses, {}, "enx42"))

    def test_ambiguous_and_off_link(self):
        routes = self.route + "\n" + self.route.replace("012A", "022A")
        self.assertIsNone(candidates(routes, self.addresses, {}, "enx42"))
        self.assertIsNone(candidates(self.route.replace("012A", "013A"), self.addresses, {}, "enx42"))
        self.assertIsNone(candidates(self.route.replace("0003", "0001"), self.addresses, {}, "enx42"))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux credential file")
    def test_persist_revoke_and_challenge(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "tether.key"
            pc = Trust(path)
            self.assertFalse(pc.verify("qr", "n", ""))
            key = pc.enroll()
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            packet = pc.announcement("qr", "n")
            self.assertNotIn(key.encode(), packet)
            proof = pc.tag("join|qr|n")
            self.assertTrue(Trust(path).verify("qr", "n", proof))
            self.assertFalse(pc.verify("qr2", "n", proof))
            self.assertFalse(pc.verify("qr", "old", proof))
            self.assertFalse(pc.verify("qr", "n", packet.decode().split("|")[-1]))
            pc.enroll()
            self.assertFalse(pc.verify("qr", "n", proof))
            os.chmod(path, 0o644)
            with self.assertRaises(PermissionError):
                Trust(path)
