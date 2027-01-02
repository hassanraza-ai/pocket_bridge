"""Disposable namespace integration for the real private-network listener."""
import asyncio
import base64
import io
import json
import os
from pathlib import Path
import shutil
import sys
import time

import aiohttp
from PIL import Image
from pyzbar.pyzbar import decode


async def wait(name):
    deadline = time.monotonic() + 40
    while not (root/name).exists():
        if time.monotonic() >= deadline:
            raise TimeoutError(name)
        await asyncio.sleep(.05)
    return (root/name).read_text()


def publish(name, data="ok"):
    temp = root/(name+".tmp")
    temp.write_text(data)
    temp.rename(root/name)


async def dashboard():
    def command(key, rev):
        print(f"PB1:ui/{rev}/{key}/0", flush=True)

    previous = 0
    invited = False
    active = False
    for raw in sys.stdin:
        state = json.loads(raw)
        phase = state["phase"]
        rev = state["revision"]
        if phase == "waiting":
            if active:
                print("PB1:quit", flush=True)
                return
            if not invited:
                assert "tether0" in state["buttons"]["lan_0"]
                command("lan_0", rev)
                invited = True
        if phase == "pair" and state.get("qr"):
            assert state["lan"] and "manual" not in state
            codes = decode(Image.open(io.BytesIO(base64.b64decode(state["qr"]))))
            assert len(codes) == 1
            publish("invitation", codes[0].data.decode())
            previous = rev
        if "compare" in state:
            assert state["compare"] == await wait("number")
            assert previous != rev
            command("accept_pair", previous)
            time.sleep(.35)
            assert not (root/"premature").exists()
            publish("approved")
            command("accept_pair", rev)
        if phase == "live" and "87%" in state.get("readings", ""):
            active = True
            publish("received")


async def phone():
    version, ticket, url = (await wait("invitation")).splitlines()
    assert version == "PBSCAN1" and len(ticket) == 32
    origin, fingerprint = url.split("/#pb1=")
    assert origin == "https://192.168.42.10:8443"
    pin = aiohttp.Fingerprint(bytes.fromhex(fingerprint))
    async with aiohttp.ClientSession() as client:
        async with client.ws_connect(origin+"/ws", ssl=pin, origin=origin) as ws:
            await ws.send_str("scan:"+ticket)
            challenge = await ws.receive_str(timeout=5)
            assert challenge.startswith("compare:") and len(challenge) == 14
            publish("number", challenge[8:])
            assert await ws.receive_str(timeout=6) == "ready"
            if not (root/"approved").exists():
                publish("premature")
                raise RuntimeError("Old revision accepted")
            await ws.send_bytes(bytes([6,87,0]))
            await wait("received")
            await wait("routed")
            await ws.send_str("ping")
            assert await ws.receive_str(timeout=4) == "pong"
            publish("complete")


async def desktop():
    shutil.copy("receiver/target/debug/pocketbridge-receiver", root/"receiver")
    ui = root/"pocketbridge"
    ui.write_text("#!/bin/sh\nexec " + sys.executable + " " + str(Path(__file__).resolve()) + " dashboard " + str(root) + "\n")
    ui.chmod(0o700)
    proc = await asyncio.create_subprocess_exec(root/"receiver", env=dict(os.environ, HOME=str(root), PYTHONPATH=os.pathsep.join(sys.path)))
    try:
        await wait("received")
        async with aiohttp.ClientSession() as client:
            async with client.get("http://198.51.100.2:8080/probe") as response:
                assert await response.text() == "upstream"
        publish("routed")
        await wait("complete")
        assert await asyncio.wait_for(proc.wait(), 8) == 0
        assert not (root/".config/pocketbridge/tether.key").exists()
        print("QR decode, stale approval refusal, live battery, simultaneous routed traffic and LAN teardown passed")
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()


async def upstream():
    async def probe(reader, writer):
        request = await reader.readuntil(b"\r\n\r\n")
        assert request.startswith(b"GET /probe ")
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 8\r\n\r\nupstream")
        await writer.drain()
        writer.close()
    async with await asyncio.start_server(probe, "198.51.100.2", 8080):
        await wait("complete")


role, directory = sys.argv[1:]
root = Path(directory)
asyncio.run({"pbpc": desktop, "pbphone": phone, "pbup": upstream, "dashboard": dashboard}[role]())
