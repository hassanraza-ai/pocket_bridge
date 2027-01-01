import unittest
from unittest.mock import Mock, patch

from windows_devices import cable_candidates, choose


class WindowsDevices(unittest.TestCase):
    endpoint = "CABLE Input (VB-Audio Virtual Cable)"

    def test_cable_requires_matching_endpoint_and_valid_format(self):
        sd = Mock()
        sd.PortAudioError = OSError
        sd.query_hostapis.return_value = [{"name": "Windows WASAPI"}]
        sd.query_devices.return_value = [
            {"name": name, "hostapi": 0, "max_output_channels": n}
            for name, n in (("Speakers", 2), ("CABLE Output", 0), (self.endpoint, 1),
                            (self.endpoint, 2), ("CABLE-B Input (VB-Audio Cable B)", 2),
                            ("CABLE Input (other)", 2))]
        sd.check_output_settings.side_effect = [None, OSError("format unsupported")]
        self.assertEqual(cable_candidates(sd), {3: (self.endpoint, "Windows WASAPI")})
        self.assertEqual(sd.check_output_settings.call_count, 2)

    @patch("windows_devices.inventory")
    def test_prompt_and_renumber(self, inventory):
        devices = (["OBS Virtual Camera"], {0: (self.endpoint, "Windows WASAPI")})
        inventory.return_value = devices
        for answers, expected in (
            (["","",""], []), (["","","yes"], []), (["bad","12",""], []),
            (["","0","n",""], []),
            (["1","0","y","y"], ["--camera","--camera-device","OBS Virtual Camera",
                                 "--cable","0","--touchpad","desktop"])):
            args = []
            choose(args, Mock(side_effect=answers))
            self.assertEqual(args, expected)
        inventory.side_effect = [devices, ([], {})]
        with self.assertRaises(RuntimeError):
            choose([], Mock(side_effect=["","0","y"]))

    @patch("windows_devices.inventory", return_value=([], {}))
    def test_no_devices(self, ignored):
        args = []
        choose(args, Mock(return_value=""))
        self.assertEqual(args, [])
