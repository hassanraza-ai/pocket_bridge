"""Simultaneous Linux browser capture through the isolated tether test network."""
import asyncio
import io
import json
import math
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import time

import aiohttp
from aiohttp import web
from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

from check_call import measure
from tether_route import DONE, LOCAL, PAIR, UPSTREAM, route, upstream


def frames():
    image = Image.effect_noise((1280, 720), 18).convert("RGB")
    draw = ImageDraw.Draw(image)
    for index in range(64):
        for bit in range(6):
            draw.rectangle((32 * bit, 0, 32 * bit + 31, 31),
                           fill="white" if index & (1 << bit) else "black")
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=72)
        yield b"\x01" + buffer.getvalue()


async def phone(client):
    sequence = list(frames())
    print("JPEG bytes", len(sequence[0]), flush=True)
    tones = [b"\x02" + b"".join(struct.pack("<h", round(10000 * math.sin(i * math.tau / period)))
                               for i in range(960)) for period in (96, 48)]
    while not PAIR.exists():
        await asyncio.sleep(.1)
    state = json.loads(PAIR.read_text())
    cert = bytes.fromhex(state["pairing"].split("#pbt1=")[1])
    async with client.ws_connect(state["url"] + "/ws", origin=state["url"],
                                 ssl=aiohttp.Fingerprint(cert)) as ws:
        await ws.send_str(state["code"])
        assert await ws.receive_str() == "ready"
        start = time.monotonic()

        async def send(rate, data):
            i = 0
            while not DONE.exists():
                await asyncio.sleep(max(0, start + i / rate - time.monotonic()))
                await ws.send_bytes(data[i % len(data)])
                i += 1

        await asyncio.gather(send(30, sequence), send(50, [tones[0]] * 50 + [tones[1]] * 50))


async def browser(mark):
    # The production dashboard disallows capture by design. Use a separate
    # loopback origin like a conferencing website, with normal browser devices.
    async def index(request):
        return web.Response(text="<title>PocketBridge browser test</title>", content_type="text/html")
    app = web.Application()
    app.router.add_get("/", index)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        await web.TCPSite(runner, "127.0.0.1", 9876).start()
        async with async_playwright() as pw:
            chrome = await pw.chromium.launch(executable_path=shutil.which("google-chrome"),
                args=["--autoplay-policy=no-user-gesture-required"])
            try:
                page = await chrome.new_page(permissions=["camera", "microphone"])
                page.on("console", lambda msg: print("Browser", msg.text, flush=True))
                await page.expose_function("markSteady", mark)
                await page.goto("http://127.0.0.1:9876")
                return await asyncio.wait_for(
                    page.evaluate(Path(__file__).with_suffix(".js").read_text()), 38)
            finally:
                await chrome.close()
    finally:
        await runner.cleanup()


def sources():
    return subprocess.check_output(["pactl", "list", "short", "sources"], text=True)


async def pc(client):
    before = route()
    assert "default via 192.168.42.1 dev tether0" in before
    assert "pocketbridge_" not in sources()
    bundle = Path("av-preview/usr/lib/pocketbridge/PocketBridge")
    command = [str(bundle)] if bundle.is_file() else [sys.executable, "bridge.py"]
    print("Testing receiver", command, flush=True)
    proc = subprocess.Popen([*command, "--tether-interface", "tether0", "--system-devices"])
    try:
        while proc.poll() is None:
            try:
                ws = await client.ws_connect(LOCAL + "/ws", origin=LOCAL)
                break
            except aiohttp.ClientConnectorError:
                await asyncio.sleep(.1)
        else:
            raise RuntimeError("Receiver failed")
        async with ws:
            state = await ws.receive_json()
            assert state["transport"] == "tether" and not state["setup"], state["setup"]
            tmp = PAIR.with_suffix(".tmp")
            tmp.write_text(json.dumps(state))
            tmp.replace(PAIR)
            last = {}
            ready = asyncio.Event()

            async def monitor():
                async for msg in ws:
                    if msg.type != aiohttp.WSMsgType.TEXT:
                        continue
                    data = json.loads(msg.data)
                    if "delivered" in data:
                        last.update(data)
                        if data["unavailable"] or min(data["delivered"].values()) >= 20:
                            ready.set()

            async def fetch():
                requests = 0
                while not sampling_done.is_set():
                    async with client.get(UPSTREAM) as r:
                        assert await r.read() == b"upstream"
                    requests += 1
                return requests

            monitor_task = asyncio.create_task(monitor())
            await asyncio.wait_for(ready.wait(), 12)
            assert not last["unavailable"], last
            sampling_done = asyncio.Event()
            network = asyncio.create_task(fetch())
            baseline = {}
            def mark():
                baseline.update(last["deviceDrops"])
                print("Drops through warm-up", baseline, flush=True)
            result = await browser(mark)
            sampling_done.set()
            requests = await network
            print("Browser measurement", json.dumps(result), flush=True)
            print("Device measurement", last, "upstream requests", requests, flush=True)
            assert requests >= 60 and before == route()
            assert result["width"] == 1280 and result["height"] == 720
            assert result["fps"] >= 29 and result["p95GapMs"] <= 50 and result["maxGapMs"] < 250
            steady = {k: n - baseline[k] for k, n in last["deviceDrops"].items()}
            print("Steady drops", steady, flush=True)
            assert steady["audio"] <= 5 and steady["video"] <= 6
            assert result["transitions"] >= 18
            assert result["probes"] >= 150 and result["audible"] >= .95 * result["probes"]
            assert not last["unavailable"]
            # Open a second, fresh browser session just as a user running
            # the standalone check would. Keep the primary benchmark separate.
            check = await measure(5)
            print("Standalone check", check, flush=True)
            assert check["width"] == 1280 and check["height"] == 720
            assert check["browserFps"] >= 29 and check["changedPreviewFps"] >= 28
            assert check["aboveMinus50dB"] >= 35
            if Path("work/test-firefox").is_file():
                from firefox_devices import verify
                await verify(sources())
            DONE.touch()
            for _ in range(50):
                if "pocketbridge_" not in sources():
                    break
                await asyncio.sleep(.1)
            assert "pocketbridge_" not in sources()
            monitor_task.cancel()
            await asyncio.gather(monitor_task, return_exceptions=True)
    finally:
        DONE.touch()
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=10)


async def run():
    async with aiohttp.ClientSession() as client:
        if sys.argv[1] == "pbup":
            await upstream()
        elif sys.argv[1] == "pbphone":
            await phone(client)
        else:
            await pc(client)


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(run(), 80))
