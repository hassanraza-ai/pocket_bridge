"""Optional native endpoints, created on first use and released at disconnect."""
import asyncio
import os
import subprocess
import sys

from linux_av import host_env


def pulse(*args):
    return subprocess.check_output(["pactl", *args], text=True, timeout=4, env=host_env()).strip()


class Outputs:
    def __init__(self, camera=False, mic=False, cable=None, camera_device=None):
        self.camera_device = camera_device
        self.use_camera = camera
        self.use_mic = mic or cable is not None
        self.cable = cable
        self.enabled = (self.use_camera, self.use_mic)
        self.stream = None
        if cable is not None:
            if cable < 0 or mic:
                raise ValueError("choose one explicit output device")
            import sounddevice
            self.sd = sounddevice
            self.device = self.sd.query_devices(cable, "output")["name"]
            self.sd.check_output_settings(device=cable, channels=2, dtype="int16", samplerate=48000)
            print("Phone audio will be sent to:", self.device, flush=True)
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
            self.cam = self.driver.Camera(width=image.width, height=image.height,
                                          fps=30,
                                          device=self.camera_device)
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
        sink = ("load-module", "module-null-sink", f"sink_name={name}",
                "channels=1", "channel_map=mono", "rate=48000")
        # PulseAudio's default null sink can buffer two seconds before the
        # first reader attaches. Ask for the 50 ms no-rewind implementation.
        try:
            module = pulse(*sink, "norewinds=true")
        except subprocess.CalledProcessError:
            # Some Pulse-compatible servers lack this module option.
            module = pulse(*sink)
        self.modules.append(module)
        self.modules.append(pulse("load-module", "module-remap-source",
                                  f"master={name}.monitor", f"source_name={name}_mic",
                                  "source_properties=device.description=PocketBridge"))
        self.player = subprocess.Popen(
            ["pacat", "--playback", "--raw", "--format=s16le", "--rate=48000",
             "--channels=1", "--latency-msec=40", "--process-time-msec=10", "--device=" + name],
            stdin=subprocess.PIPE, pipesize=4096, env=host_env())

    def _write(self, data):
        if self.cable is not None:
            if self.stream is None:
                if self.sd.query_devices(self.cable, "output")["name"] != self.device:
                    raise OSError("Output changed. Check device IDs and restart.")
                self.stream = self.sd.RawOutputStream(device=self.cable, channels=2,
                                                      dtype="int16", samplerate=48000)
                self.stream.start()
            # Duplicate each little-endian mono sample into left and right.
            stereo = bytearray(2 * len(data))
            stereo[0::4] = stereo[2::4] = data[0::2]
            stereo[1::4] = stereo[3::4] = data[1::2]
            self.stream.write(stereo)
            return
        if self.player is None:
            self._start_audio()
        self.player.stdin.write(data)
        self.player.stdin.flush()

    async def audio(self, data):
        if self.use_mic:
            try:
                await asyncio.to_thread(self._write, data)
            except Exception as exc:
                print("Microphone unavailable:", exc, file=sys.stderr)
                self.use_mic = False
                await asyncio.to_thread(self._stop_audio)

    def _stop_audio(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None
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
        self.use_camera, self.use_mic = self.enabled
        if self.cam is not None:
            await asyncio.to_thread(self.cam.close)
            self.cam = None


class DeviceQueues:
    """Isolate optional driver writes from preview, control and each other."""
    def __init__(self, backend):
        self.backend = backend
        self.workers = {}
        self.pending = {"video": asyncio.Queue(1), "audio": asyncio.Queue(4)}
        self.drops = {"video": 0, "audio": 0}
        self.failed = set()
        self.delivered = {"video": 0, "audio": 0}
        self.closing = False

    async def drain(self, kind):
        queue = self.pending[kind]
        write = getattr(self.backend, kind)
        while (item := await queue.get()) is not None:
            when, value = item
            if asyncio.get_running_loop().time() - when > .1:
                self.drops[kind] += 1
                continue
            try:
                await write(value)
            except Exception as exc:
                print("Output unavailable:", kind, exc, file=sys.stderr)
                self.failed.add(kind)
                return
            if not (self.backend.use_camera if kind == "video" else self.backend.use_mic):
                self.failed.add(kind)
                return
            self.delivered[kind] += 1

    def enqueue(self, kind, value):
        if self.closing or kind in self.failed:
            return
        queue = self.pending[kind]
        if queue.full():
            queue.get_nowait()
            self.drops[kind] += 1
        queue.put_nowait((asyncio.get_running_loop().time(), value))
        if kind not in self.workers:
            self.workers[kind] = asyncio.create_task(self.drain(kind))

    async def video(self, image):
        if self.backend.use_camera:
            self.enqueue("video", image)

    async def audio(self, data):
        if self.backend.use_mic:
            self.enqueue("audio", data)

    async def stop(self):
        self.closing = True
        for kind in self.workers:
            queue = self.pending[kind]
            while not queue.empty():
                queue.get_nowait()
            if not self.workers[kind].done():
                queue.put_nowait(None)
        # Let in-flight writes finish before closing their native handles.
        await asyncio.gather(*self.workers.values())
        self.workers.clear()
        # A worker can fail during its last write and leave a stop marker behind.
        for queue in self.pending.values():
            while not queue.empty():
                queue.get_nowait()
        try:
            await self.backend.stop()
        finally:
            self.drops = {"video": 0, "audio": 0}
            self.delivered = {"video": 0, "audio": 0}
            self.failed.clear()
            self.closing = False
