"""Black-box checks with the emulator listener restricted to loopback."""
import asyncio
import sys
import json
import aiohttp
import os
import io
import hashlib
from PIL import Image
import base64


async def exercise():
    exe = sys.argv[1]
    if os.name == 'nt' and not exe.endswith('.exe'):
        exe += '.exe'
    proc = await asyncio.create_subprocess_exec(exe, "--emulator",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, limit=2000000)

    async def view(phase, text=""):
        while True:
            line = await asyncio.wait_for(proc.stdout.readline(), 6)
            assert line, "receiver exited"
            data = json.loads(line)
            if data["phase"] == phase and text in data.get("readings", ""):
                return data

    origin = "https://127.0.0.1:8443"
    try:
        async with aiohttp.ClientSession() as client:
            first = await view("pair")
            pin = aiohttp.Fingerprint(bytes.fromhex(first["address"].split("=")[-1]))
            async with client.head(origin + "/", ssl=pin) as response:
                assert response.status == 200
            async with client.ws_connect(origin+"/ws", ssl=pin, origin=origin) as socket:
                await socket.send_str(first["manual"])
                assert await socket.receive_str(timeout=4) == "ready"
                await socket.send_str("touch:request")
                assert await socket.receive_str(timeout=4) == "input:pending"
                request = await view("live")
                while not request["pending"]:
                    request = await view("live")
                proc.stdin.write(f"PB1:ui/{request['revision']}/decline_input/0\n".encode())
                assert await socket.receive_str(timeout=4) == "input:declined"
                await socket.send_str("session:idle")
                assert await socket.receive_str(timeout=4) == "session:idle"
                await socket.send_str("start")
                async def restart():
                    await socket.send_str("session:idle")
                    assert await socket.receive_str(timeout=4) == "session:idle"
                    await view("standby")
                    await socket.send_str("start")

                async def review(key, arg="0"):
                    for _ in range(25):
                        state = await view("live")
                        if key in state["buttons"]:
                            proc.stdin.write(f"PB1:ui/{state['revision']}/{key}/{arg}\n".encode())
                            return
                    raise AssertionError(key)

                # Exercise validated JPEG + PCM ingress without opening any real device.
                frame = io.BytesIO()
                Image.new("RGB", (1280, 720), "#168878").save(frame, format="JPEG")
                await socket.send_str("call:video,audio")
                await socket.send_bytes(b"\x01" + frame.getvalue())
                await socket.send_bytes(b"\x02" + b"\x00\x40"*960)
                async with asyncio.timeout(8):
                    while True:
                        state = await view("live")
                        if state.get("preview") and state["level"] == .5:
                            assert base64.b64decode(state["preview"]) == frame.getvalue()
                            assert all(state[k]["failed"] == 0 for k in ("audio", "video"))
                            break
                await socket.send_str("desk:check")
                assert (await socket.receive_str(timeout=4)).startswith("desk:")
                await socket.send_str("session:idle")
                assert await socket.receive_str(timeout=4) == "session:idle"
                stopped = await view("standby")
                assert not stopped.get("preview") and stopped["level"] == 0
                await socket.send_str("start")
                print("720p preview, PCM meter and media cleanup passed")
                await socket.send_bytes(bytes([3])+b"[0,1,2,3,null,null,null]")
                await view("live", "motion")
                await socket.send_bytes(bytes([10])+b'["motion",3,null]')
                await socket.send_str("radios:start")
                await socket.send_str("radios:hotspot:on")
                await review("radio_scan")
                assert await socket.receive_str(timeout=4) == "radios:scan"
                await socket.send_str("radios:scanning")
                await socket.send_str("radios:device:0123456789abcdef:Headset")
                await socket.send_str("radios:done")
                await review("radio_read")
                assert await socket.receive_str(timeout=4) == "radios:read:0123456789abcdef"
                await socket.send_str("radios:reading")
                await socket.send_str("radios:battery:80")
                await restart()
                for incoming in (True, False):
                    await socket.send_str("parcel:open")
                    assert await socket.receive_str(timeout=4) == "parcel:ready"
                    payload = b"Hello?"
                    digest = "parcel:digest:" + hashlib.sha256(payload).hexdigest()
                    if incoming:
                        await socket.send_str('parcel:offer:{"kind":"text","size":6,"name":"Text"}')
                        await review("receive")
                        assert await socket.receive_str(timeout=4) == "parcel:next"
                        await socket.send_bytes(bytes([13]) + payload)
                        assert await socket.receive_str(timeout=4) == "parcel:next"
                        await socket.send_str(digest)
                        assert await socket.receive_str(timeout=4) == "parcel:done"
                    else:
                        await review("text_send", base64.b64encode(payload).decode())
                        assert (await socket.receive_str(timeout=4)).startswith("parcel:offer:")
                        await socket.send_str("parcel:next")
                        assert await socket.receive_bytes(timeout=4) == bytes([13]) + payload
                        await socket.send_str("parcel:next")
                        assert await socket.receive_str(timeout=4) == digest
                        await socket.send_str("parcel:done")
                    await restart()
                print("Radio, pointer consent, sensor revocation and bidirectional text transfer passed")
                for n in range(3):
                    await socket.send_bytes(bytes([6, 68, 1]))
                    await view("live", "68%")
                    await socket.send_str("session:idle")
                    assert await socket.receive_str(timeout=4) == "session:idle"
                    standby = await view("standby")
                    assert not standby.get("readings")
                    await socket.send_str("start")
                await socket.send_str("ping")
                assert await socket.receive_str(timeout=4) == "pong"
            second = await view("pair")
            assert first["manual"] != second["manual"]
            async with client.ws_connect(origin+"/ws", ssl=pin, origin=origin) as socket:
                await socket.send_str(first["manual"])
                assert (await socket.receive(timeout=4)).type == aiohttp.WSMsgType.CLOSE
            fresh = await view("pair")
            async with client.ws_connect(origin+"/ws", ssl=pin, origin=origin) as socket:
                await socket.send_str(fresh["manual"])
                assert await socket.receive_str(timeout=4) == "ready"
                await socket.send_str("touch:request")
                assert await socket.receive_str(timeout=4) == "input:pending"
                await socket.send_bytes(bytes([4, 0, 1, 2]))
                reply = await socket.receive(timeout=5)
                assert reply.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR)
            print("Unapproved cursor input refused")
            print("Pinned TLS, pairing, battery, three tool switches, disconnect and replay rejection passed")
    finally:
        proc.stdin.close()
        assert await asyncio.wait_for(proc.wait(), 6) == 0


asyncio.run(exercise())
