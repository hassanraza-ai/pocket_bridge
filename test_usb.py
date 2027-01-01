import unittest
from unittest.mock import patch, Mock

from identity import ephemeral_identity
from usb_link import Cable, CableError, PORT


class UsbTest(unittest.TestCase):
    def test_identity(self):
        ephemeral_identity("127.0.0.1", usb=True)
        with self.assertRaises(ValueError):
            ephemeral_identity("192.168.1.9", usb=True)
        with self.assertRaises(ValueError):
            ephemeral_identity("127.0.0.1")

    def test_authorized_usb(self):
        cable = Cable()
        cable.adb = "adb"
        def run(command, **kwargs):
            if "get-serialno" in command:
                self.assertEqual(command, ["adb", "-d", "get-serialno"])
                result = "abc"
            else:
                self.assertEqual(command[:3], ["adb", "-s", "abc"])
                result = "device" if "get-state" in command else "UsbFfs tcp:8443 tcp:8443"
            return Mock(stdout=result, returncode=0)
        with patch("usb_link.subprocess.run", side_effect=run) as commands:
            cable.open()
            cable.close()
            cable.close()
            called = [c.args[0][3:] for c in commands.call_args_list]
            self.assertIn(["reverse", "--no-rebind", PORT, PORT], called)
            self.assertEqual(called.count(["reverse", "--remove", PORT]), 1)

    def test_busy_port_never_removed(self):
        cable = Cable()
        cable.command = Mock(side_effect=["abc", "device", CableError("busy")])
        with self.assertRaises(CableError):
            cable.open()
        cable.close()
        self.assertEqual(cable.command.call_count, 3)

    def test_changed_mapping_preserved(self):
        cable = Cable()
        cable.owned = True
        cable.command = Mock(return_value="UsbFfs tcp:8443 tcp:9000")
        cable.close()
        cable.command.assert_called_once_with("reverse", "--list")

    def test_debug_permission(self):
        cable = Cable()
        cable.adb = "adb"
        with patch("usb_link.subprocess.run", return_value=Mock(returncode=1, stderr="device unauthorized")):
            with self.assertRaisesRegex(CableError, "allow USB debugging"):
                cable.select()
