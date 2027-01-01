import unittest

from phone_radios import Radios


class PhoneRadios(unittest.TestCase):
    def test_discovery_selection_and_read(self):
        radio = Radios()
        self.assertIsNone(radio.command("stale", "scan"))
        self.assertTrue(radio.receive("radios:hotspot:on"))
        self.assertEqual(radio.command(radio.ticket, "scan"), "radios:scan")
        self.assertIsNone(radio.command(radio.ticket, "scan"))
        self.assertTrue(radio.receive("radios:scanning"))
        self.assertFalse(radio.receive("radios:device:0123456789abcdef:bad\nname"))
        for i in range(8):
            self.assertTrue(radio.receive(f"radios:device:{i:016x}:Sensor {i}"))
        self.assertFalse(radio.receive("radios:device:aaaaaaaabbbbbbbb:other"))
        self.assertTrue(radio.receive("radios:done"))
        self.assertIsNone(radio.command(radio.ticket, "read:aaaaaaaabbbbbbbb"))
        self.assertTrue(radio.command(radio.ticket, "read:" + "0" * 16))
        self.assertFalse(radio.receive("radios:battery:42"))
        self.assertTrue(radio.receive("radios:reading"))
        self.assertFalse(radio.receive("radios:battery:101"))
        self.assertTrue(radio.receive("radios:battery:42"))
        self.assertEqual(radio.report()["battery"], 42)
        self.assertTrue(radio.receive("radios:hotspot:off"))
        self.assertEqual(radio.report()["hotspot"], "off")
        self.assertTrue(radio.command(radio.ticket, "scan"))
        self.assertFalse(radio.report()["devices"])
        self.assertTrue(radio.receive("radios:denied"))
        self.assertIsNone(radio.command(radio.ticket, "read:" + "0" * 16))

    def test_reporting_capability_independent_from_ble(self):
        for mode in ("legacy", "listening", "unavailable"):
            radio = Radios()
            self.assertFalse(radio.receive("radios:report:configure"))
            self.assertTrue(radio.receive("radios:report:" + mode))
            self.assertTrue(radio.receive("radios:unsupported"))
            self.assertFalse(radio.receive("radios:report:" + mode))
            self.assertEqual(radio.report()["reporting"], mode)
            self.assertEqual(radio.report()["hotspot"], "unknown")

    def test_no_unapproved_data_or_operations(self):
        r = Radios()
        for msg in ("radios:battery:42", "radios:device:0123456789abcdef:Thing",
                    "radios:hotspot:secret", "radios:scanning", "radios:reading"):
            self.assertFalse(r.receive(msg))
        self.assertIsNone(r.command(r.ticket, "write:00"))
        self.assertTrue(r.receive("radios:unsupported"))
        self.assertIsNone(r.command(r.ticket, "scan"))
