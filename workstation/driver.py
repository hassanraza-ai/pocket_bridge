"""Compatibility adapter for the existing installed virtual device drivers.

Only the local Rust receiver launches this command. No network listener, default
audio route, or remote device selection is available in this mode.
"""
import asyncio
import contextlib
import io
import json
import sys


def endpoints():
    if sys.platform == "win32":
        from windows_devices import inventory
        cameras, cables = inventory()
        return cameras, {f"{index} · {name} · {host}": index
                         for index, (name, host) in cables.items()}
    return ["Installed Mac virtual camera"], {}


def read_block(stream, video):
    size = stream.read(4)
    if not size:
        return None
    if len(size) != 4:
        raise ValueError("Incomplete header")
    length = int.from_bytes(size, "big")
    if not (1 <= length <= 524288 if video else length == 1920):
        raise ValueError("Invalid media size")
    block = stream.read(length)
    if len(block) != length:
        raise ValueError("Incomplete media")
    if not video:
        return block
    from PIL import Image
    with Image.open(io.BytesIO(block), formats=["JPEG"]) as image:
        if max(image.size) > 1920 or image.width * image.height > 2073600:
            raise ValueError("Invalid frame dimensions")
        return image.convert("RGB")


async def stream(kind, label):
    from outputs import Outputs
    cameras, cables = endpoints()
    if kind == "--studio-camera" and label in cameras:
        video = True
        out = Outputs(camera=True, camera_device=label if sys.platform == "win32" else None)
    elif kind == "--studio-audio" and label in cables:
        video = False
        out = Outputs(cable=cables[label])
    else:
        raise ValueError("Selected endpoint no longer available")
    try:
        while True:
            value = read_block(sys.stdin.buffer, video)
            if value is None:
                break
            if video:
                await out.video(value)
                if not out.use_camera:
                    raise RuntimeError("Camera failed")
            else:
                await out.audio(value)
                if not out.use_mic:
                    raise RuntimeError("Cable failed")
    finally:
        await out.stop()


def run():
    if sys.argv[1:] == ["--studio-inventory"]:
        with contextlib.redirect_stdout(sys.stderr):
            cameras, cables = endpoints()
        print(json.dumps([cameras, list(cables)]))
    elif len(sys.argv) == 3:
        asyncio.run(stream(*sys.argv[1:]))
    else:
        raise SystemExit(2)
