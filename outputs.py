"""Optional native endpoints, created on first use and released at disconnect."""
import asyncio
import os
import subprocess
import sys


def pulse(*args):
    return subprocess.check_output(["pactl", *args], text=True, timeout=4).strip()


class Outputs:
    def __init__(self, camera=False, mic=False):
        self.use_camera = camera
        self.use_mic = mic
        self.cam = self.player = None
        self.modules = []
        if camera:
            import numpy
            import pyvirtualcam
            self.np = numpy
            self.driver = pyvirtualcam
        if mic and not sys.platform.startswith("linux"):
            raise SystemExit("--mic requires Linux with pactl and pacat")

    def _frame(self, image):
        if self.cam is None:
            self.cam = self.driver.Camera(width=640, height=480, fps=15)
            print("Camera:", self.cam.device)
        self.cam.send(self.np.asarray(image))

    async def video(self, image):
        if self.use_camera:
            try:
                await asyncio.to_thread(self._frame, image)
            except Exception as exc:
                print("Camera unavailable:", exc, file=sys.stderr)
                self.use_camera = False

    def _start_audio(self):
        name = f"pocketbridge_{os.getpid()}"
        self.modules.append(pulse("load-module", "module-null-sink", f"sink_name={name}",
                                  "channels=1", "channel_map=mono", "rate=48000"))
        self.modules.append(pulse("load-module", "module-remap-source",
                                  f"master={name}.monitor", f"source_name={name}_mic",
                                  "source_properties=device.description=PocketBridge"))
        self.player = subprocess.Popen(
            ["pacat", "--playback", "--raw", "--format=s16le", "--rate=48000",
             "--channels=1", "--latency-msec=60", "--device=" + name],
            stdin=subprocess.PIPE)

    def _write(self, data):
        if self.player is None:
            self._start_audio()
        self.player.stdin.write(data)
        self.player.stdin.flush()

    async def audio(self, data):
        if self.use_mic:
            try:
                await asyncio.to_thread(self._write, data)
            except (OSError, subprocess.SubprocessError) as exc:
                print("Microphone unavailable:", exc, file=sys.stderr)
                self.use_mic = False
                await asyncio.to_thread(self._stop_audio)

    def _stop_audio(self):
        if self.player is not None:
            self.player.terminate()
            self.player.wait()
            try:
                self.player.stdin.close()
            except BrokenPipeError:
                pass
            self.player = None
        while self.modules:
            module = self.modules.pop()
            try:
                pulse("unload-module", module)
            except (OSError, subprocess.SubprocessError):
                print("Could not unload Pulse module", module, file=sys.stderr)

    async def stop(self):
        await asyncio.to_thread(self._stop_audio)
        if self.cam is not None:
            await asyncio.to_thread(self.cam.close)
            self.cam = None
