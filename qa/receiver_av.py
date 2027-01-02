"""Exercise the release Rust binary with a private synthetic call on the CI runner."""
import asyncio
import io
import json
import math
import re
import struct
import aiohttp
from PIL import Image, ImageDraw


def sample(i):
    frame = Image.new("RGB", (1280, 720), "#164148")
    draw = ImageDraw.Draw(frame)
    x = 15 * i
    draw.rectangle((x, 80, x+220, 640), fill="#74f1ce")
    jpeg = io.BytesIO()
    frame.save(jpeg, "JPEG", quality=80)
    return b"\x01" + jpeg.getvalue()


async def exercise():
    frames = [sample(i) for i in range(60)]
    block = bytes([2]) + b"".join(struct.pack("<h", int(6000*math.sin(i*math.pi/48))) for i in range(960))
    proc = await asyncio.create_subprocess_exec("receiver/target/release/pocketbridge-receiver", "--emulator",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, limit=2000000)

    async def view():
        line = await asyncio.wait_for(proc.stdout.readline(), 5)
        assert line, "receiver closed"
        return json.loads(line)

    async def feed(hz, packets):
        loop = asyncio.get_running_loop()
        start = loop.time()
        for i in range(35*hz):
            await asyncio.sleep(max(0, start+i/hz-loop.time()))
            await ws.send_bytes(packets[i % len(packets)])

    origin = "https://127.0.0.1:8443"
    try:
        async with aiohttp.ClientSession() as client:
            pair = await view()
            pin = aiohttp.Fingerprint(bytes.fromhex(pair["address"].split("=")[-1]))
            async with client.ws_connect(origin+"/ws", ssl=pin, origin=origin) as ws:
                await ws.send_str(pair["manual"])
                assert await ws.receive_str(timeout=5) == "ready"
                await ws.send_str("call:video,audio")
                jobs = [asyncio.create_task(feed(30, frames)), asyncio.create_task(feed(50, [block]))]
                try:
                    async with asyncio.timeout(32):
                        started = False
                        while True:
                            state = await view()
                            assert state["phase"] == "live"
                            if state.get("notice"):
                                raise AssertionError(state["notice"])
                            if not started and state["video"].get("rate", 0) >= 25 and state["audio"].get("rate", 0) >= 40:
                                proc.stdin.write(f"PB1:ui/{state['revision']}/call_button/0\n".encode())
                                started = True
                            if started and state["buttons"].get("call_button") == "Test my call" and state.get("health"):
                                print(state["health"], state["video"], state["audio"])
                                assert "Audio detected" in state["health"]
                                rates = re.findall(r"([\d.]+) (?:changed )?fps", state["health"])
                                assert len(rates) == 2 and min(map(float, rates)) >= 27
                                break
                finally:
                    for job in jobs:
                        job.cancel()
                    await asyncio.gather(*jobs, return_exceptions=True)
    finally:
        proc.stdin.close()
        await asyncio.wait_for(proc.wait(), 10)


asyncio.run(exercise())
