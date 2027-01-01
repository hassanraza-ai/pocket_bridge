"""Read back synthetic signals from Linux virtual devices on an isolated test host."""
import argparse
import asyncio
import math
import os
import struct

from PIL import Image

from outputs import Outputs, pulse


async def check_audio():
    out = Outputs(mic=True)
    name = f"pocketbridge_{os.getpid()}_mic"
    reader = None
    tone = b"".join(struct.pack("<h", round(10000 * math.sin(i * math.tau / 96)))
                    for i in range(960))
    try:
        await out.audio(tone)
        if name not in pulse("list", "short", "sources"):
            raise RuntimeError("No virtual microphone")
        reader = await asyncio.create_subprocess_exec(
            "parec", "--raw", "--format=s16le", "--rate=48000", "--channels=1",
            "--latency-msec=50", "--device=" + name, stdout=asyncio.subprocess.PIPE)
        for _ in range(300):
            await out.audio(tone)
            await asyncio.sleep(.02)
            try:
                block = await asyncio.wait_for(reader.stdout.readexactly(1920), .01)
            except TimeoutError:
                continue
            samples = struct.unpack("<960h", block)
            # Measure the 500 Hz component over ten periods.
            magnitude = abs(sum(x * complex(math.cos(i * math.tau / 96),
                                            math.sin(i * math.tau / 96))
                                for i, x in enumerate(samples))) / 480
            if magnitude > 2000:
                print(f"Virtual microphone returned 500 Hz, amplitude {magnitude:.0f}")
                break
        else:
            raise RuntimeError("Missing test tone")
    finally:
        if reader and reader.returncode is None:
            reader.terminate()
            await reader.communicate()
        await out.stop()
    if name in pulse("list", "short", "sources"):
        raise RuntimeError("Virtual source remained after stop")


async def check_camera(size=(640, 480), device=None):
    out = Outputs(camera=True, camera_device=device)
    image = Image.new("RGB", size, (20, 190, 40))
    reader = None
    try:
        await out.video(image)
        if not out.cam:
            raise RuntimeError("No virtual camera")
        if device and out.cam.device != device:
            raise RuntimeError("Wrong virtual camera selected")
        reader = await asyncio.create_subprocess_exec(
            "ffmpeg", "-v", "error", "-f", "v4l2", "-i", out.cam.device,
            "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1",
            stdout=asyncio.subprocess.PIPE)
        capture = asyncio.create_task(reader.communicate())
        for _ in range(150):
            if capture.done():
                break
            await out.video(image)
            await asyncio.sleep(1 / 15)
        if not capture.done():
            reader.kill()
        data, _ = await capture
        if reader.returncode or len(data) != image.width * image.height * 3:
            raise RuntimeError(f"Could not capture {size} frame")
        pixel = Image.frombytes("RGB", image.size, data).getpixel((image.width // 2, image.height // 2))
        if any(abs(a - b) > 20 for a, b in zip(pixel, image.getpixel((320, 240)))):
            raise RuntimeError(f"Unexpected color {pixel}")
        print(f"Virtual camera returned {image.width}x{image.height} frame, center pixel {pixel}")
    finally:
        if reader and reader.returncode is None:
            reader.kill()
            await reader.wait()
        await out.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device", choices=["audio", "camera", "hd"])
    parser.add_argument("--camera-device")
    args = parser.parse_args()
    asyncio.run(check_audio() if args.device == "audio" else check_camera((1280, 720) if args.device == "hd" else (640, 480), args.camera_device))
