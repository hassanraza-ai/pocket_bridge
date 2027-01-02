"""Black-box checks with the emulator listener restricted to loopback."""
import asyncio
import sys
import json
import aiohttp


async def exercise():
    proc = await asyncio.create_subprocess_exec(sys.argv[1], "--emulator",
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
                await socket.send_str("tablet:request")
                assert await socket.receive_str(timeout=4) == "input:pending"
                request = await view("live")
                while not request["pending"]:
                    request = await view("live")
                proc.stdin.write(f"PB1:ui/{request['revision']}/decline_input/0\n".encode())
                assert await socket.receive_str(timeout=4) == "input:declined"
                await socket.send_str("session:idle")
                assert await socket.receive_str(timeout=4) == "session:idle"
                await socket.send_str("start")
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
            print("Pinned TLS, pairing, battery, three tool switches, disconnect and replay rejection passed")
    finally:
        proc.stdin.close()
        await asyncio.wait_for(proc.wait(), 6)


asyncio.run(exercise())
