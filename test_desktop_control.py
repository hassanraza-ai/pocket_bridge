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


class CallHealthTest(unittest.TestCase):
    def setUp(self):
        self.health = control.CallHealth()

    def sample(self, t, expected=("video", "audio"), video=30, audio=50, peak=.2,
               skips=0, failed=(), arrivals=None, enabled=(True, True)):
        return self.health.update(dict(phase="live", at=t, expected=expected, failed=failed, enabled=enabled,
            delivered={"video": int(video*t), "audio": int(audio*t)}, peak=peak,
            drops={"video": skips, "audio": 0},
            arrivals={k: t for k in expected} if arrivals is None else arrivals))

    def test_diagnosis_and_recovery(self):
        self.sample(0)
        self.assertIn("Linux is receiving", self.sample(2))
        self.assertIn("27 fps", self.sample(4, video=20))
        self.assertIn("skipping", self.sample(6, skips=4))
        self.assertIn("failed", self.sample(7, skips=4, failed=["audio"]))
        self.assertIn("stopped arriving", self.sample(8, skips=4, arrivals={"video": 2, "audio": 8}))
        self.assertIn("Linux is receiving", self.sample(10, skips=4))
        self.assertIn("Very quiet", self.sample(16, skips=4, peak=0))
        self.assertIn("Linux is receiving", self.sample(18, skips=4))

    def test_startup_single_device_and_disconnect(self):
        self.sample(0, expected=("video",), arrivals={})
        self.assertIn("Android permissions", self.sample(5, expected=("video",), arrivals={}))
        self.assertIn("unavailable", self.sample(6, expected=("video",), enabled=(False, True)))
        self.assertIn("stalled", self.sample(8, expected=("video",), video=22.5))
        self.health.update({"phase": "pair"})
        self.assertFalse(self.health.active)
        self.sample(0, expected=("audio",))
        self.assertIn("receiving microphone.", self.sample(3, expected=("audio",)))
        self.assertEqual(self.health.update({"phase": "live", "speaker": "active"}), "")

    def test_consumer_result(self):
        self.assertIn("30.0 fps", control.check_result(
            b'{"browserFps":30,"changedPreviewFps":20,"aboveMinus50dB":4}'))
        self.assertIn("Playwright", control.check_result(b'{"error":"missing"}'))
        self.assertIn("interrupted", control.check_result(b'bad result'))
