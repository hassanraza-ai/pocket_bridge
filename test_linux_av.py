import asyncio
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image

from linux_av import configure, host_env, webcam
from outputs import DeviceQueues, Outputs


class Detection(unittest.TestCase):
    def test_virtual_node_must_have_unique_matching_name_and_access(self):
        root = Mock()
        labels = []
        root.glob.return_value = labels
        for n, name in enumerate(["Unrelated", "PocketBridge", "PocketBridge"]):
            label = Mock()
            label.parent = Path(f"video{n}")
            label.read_text.return_value = name + "\n"
            labels.append(label)
            with patch("linux_av.os.access", return_value=True):
                self.assertEqual(webcam(root)[0], str(Path("/dev/video1")) if n == 1 else None)
        labels.pop()
        with patch("linux_av.os.access", return_value=False):
            self.assertIn("permissions", webcam(root)[1])

    def test_unavailable_outputs_degrade_independently(self):
        args = SimpleNamespace()
        for node, mic_error in [("/dev/video42", "no audio"), (None, None), (None, "no audio")]:
            with patch("linux_av.webcam", return_value=(node, None if node else "no camera")), \
                    patch("linux_av.microphone", return_value=mic_error):
                notes = configure(args)
                self.assertEqual(args.camera, bool(node))
                self.assertEqual(args.mic, not mic_error)
                self.assertEqual(len(notes), int(not node) + int(bool(mic_error)))

    def test_frozen_linux_helpers_use_host_libraries(self):
        with patch("sys.platform", "linux"), patch("sys.frozen", True, create=True), \
                patch.dict(os.environ, {"LD_LIBRARY_PATH": "bundle", "LD_LIBRARY_PATH_ORIG": "host"}):
            self.assertEqual(host_env()["LD_LIBRARY_PATH"], "host")
            self.assertEqual(os.environ["LD_LIBRARY_PATH"], "bundle")

    def test_legacy_pulse_fallback_and_cleanup(self):
        with patch("sys.platform", "linux"), patch("outputs.subprocess.Popen"), \
                patch("outputs.pulse", side_effect=[subprocess.CalledProcessError(1, "pactl"),
                                                   "4", "5", "", ""]) as pulse:
            out = Outputs(mic=True)
            out._start_audio()
            self.assertIn("norewinds=true", pulse.call_args_list[0].args)
            self.assertNotIn("norewinds=true", pulse.call_args_list[1].args)
            out._stop_audio()
            self.assertEqual([c.args for c in pulse.call_args_list[-2:]],
                             [("unload-module", "5"), ("unload-module", "4")])


class Devices(unittest.IsolatedAsyncioTestCase):
    async def test_sd_and_hd_advertise_thirty(self):
        for size in [(640, 480), (1280, 720)]:
            out = Outputs()
            out.driver = Mock()
            out.np = Mock()
            out.use_camera = True
            await out.video(Image.new("RGB", size))
            self.assertEqual(out.driver.Camera.call_args.kwargs["fps"], 30)
            await out.stop()

    async def test_new_session_retries_failed_device(self):
        out = Mock()
        out.audio = AsyncMock()
        out.stop = AsyncMock()
        out.use_mic = True
        out.audio.side_effect = [OSError("lost"), None]
        devices = DeviceQueues(out)
        await devices.audio(b"first")
        await devices.workers["audio"]
        self.assertIn("audio", devices.failed)
        await devices.stop()
        await devices.audio(b"second")
        await asyncio.sleep(0)
        self.assertEqual(devices.delivered["audio"], 1)
        await devices.stop()
        self.assertFalse(devices.failed)
        self.assertEqual(devices.delivered["audio"], 0)
