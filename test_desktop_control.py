import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from desktop import control


class DesktopControl(unittest.TestCase):
    def test_startup_never_replaces_unrelated_content(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "autostart" / "entry.desktop"
            control.startup(True, path)
            self.assertIn("TryExec=/usr/bin/pocketbridge-desktop", path.read_text())
            control.startup(False, path)
            self.assertFalse(path.exists())
            path.write_text("custom")
            for enable in (True, False):
                with self.assertRaises(OSError):
                    control.startup(enable, path)
            self.assertEqual(path.read_text(), "custom")

    def test_authorization_fixed_program_and_actions(self):
        with patch.object(control, "HERE", control.HELPER.parent), \
                patch.object(control, "HELPER") as helper, patch.object(control.subprocess, "run") as call:
            helper.parent = control.HERE
            helper.stat.return_value.st_uid = 0
            call.return_value.returncode = 126
            self.assertEqual(control.setup("install"), 126)
            self.assertEqual(call.call_args.args[0],
                             ["/usr/bin/pkexec", "--disable-internal-agent", str(helper), "install"])
            helper.stat.return_value.st_uid = 1000
            self.assertEqual(control.setup("install"), 10)
            with self.assertRaises(ValueError):
                control.setup("anything-else")
            call.assert_called_once()

    def test_measurements_reset_on_disconnect(self):
        rates = control.Rates()
        for n in range(3):
            rates.update({"phase": "live", "at": n/2, "delivered": {"video": 15*n, "audio": 25*n}})
        self.assertEqual((rates.camera, rates.mic), (30, 50))
        rates.update({"phase": "standby"})
        self.assertEqual((rates.camera, rates.mic), (None, None))
