"""Run three isolated peers to verify simultaneous sharing and routed traffic."""
import asyncio
import io
import json
from pathlib import Path
import signal
import subprocess
import sys

import aiohttp
from aiohttp import web
from PIL import Image

LOCAL = "http://127.0.0.1:8765"
UPSTREAM = "http://198.51.100.2:9000/"
PAIR = Path(sys.argv[2]) / "pair.json"
DONE = PAIR.with_name("done")


async def upstream():
    async def handle(request):
        assert request.remote == "192.168.42.10"
        await asyncio.sleep(.15)
        return web.Response(body=b"upstream")
    app = web.Application()
    app.router.add_get("/", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        await web.TCPSite(runner, "198.51.100.2", 9000).start()
        while not DONE.exists():
            await asyncio.sleep(.1)
    finally:
        await runner.cleanup()


async def phone(client):
    while not PAIR.exists():
        await asyncio.sleep(.1)
    state = json.loads(PAIR.read_text())
    cert = bytes.fromhex(state["pairing"].split("#pbt1=")[1])
    frame = io.BytesIO()
    Image.new("RGB", (640, 480), (36, 100, 120)).save(frame, "JPEG")
    async with client.ws_connect(state["url"] + "/ws", origin=state["url"],
                                 ssl=aiohttp.Fingerprint(cert)) as ws:
        await ws.send_str(state["code"])
        assert (await ws.receive()).data == "ready"
        while not DONE.exists():
            await ws.send_bytes(b"\x01" + frame.getvalue())
            await asyncio.sleep(.05)


def route():
    return subprocess.check_output(["ip", "-4", "route"], text=True)


async def pc(client):
    before = route()
    assert "default via 192.168.42.1 dev tether0" in before
    proc = subprocess.Popen([sys.executable, "bridge.py", "--tether-interface", "tether0"])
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
            assert state["transport"] == "tether"
            tmp = PAIR.with_suffix(".tmp")
            tmp.write_text(json.dumps(state))
            tmp.replace(PAIR)
            async def fetch():
                for _ in range(5):
                    async with client.get(UPSTREAM) as response:
                        assert await response.read() == b"upstream"
            task = None
            frames = 0
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.BINARY:
                    assert msg.data.startswith(b"\xff\xd8")
                    frames += 1
                    if task is None:
                        task = asyncio.create_task(fetch())
                    if task.done():
                        break
            await task
            assert frames > 3 and route() == before
            print(f"{frames} JPEGs received while 5 requests crossed the same USB gateway. Routes unchanged.")
            DONE.touch()
            await asyncio.sleep(.3)
    finally:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=5)


async def run():
    async with aiohttp.ClientSession() as client:
        if sys.argv[1] == "pbup":
            await upstream()
        elif sys.argv[1] == "pbphone":
            await phone(client)
        else:
            await pc(client)


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(run(), 25))
