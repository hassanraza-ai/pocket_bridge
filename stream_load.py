"""Exercise a paired receiver on loopback with generated data only."""
import asyncio
import io
import json
import time

from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

from bridge import Session, app
from outputs import Outputs


async def run(seconds=30):
    mobile, local = "https://127.0.0.1:8443", "http://127.0.0.1:8765"
    session = Session(Outputs(), mobile)
    buf = io.BytesIO()
    Image.effect_noise((640, 480), 42).convert("RGB").save(buf, "JPEG", quality=75)
    video = b"\x01" + buf.getvalue()
    audio = b"\x02" + bytes(1920)
    received = [0, 0, 0]

    async def connect(client, origin):
        return await client.ws_connect("/ws", headers={"Host": origin.split("//")[1], "Origin": origin})

    async with TestClient(TestServer(app(session, mobile, True))) as sender, \
               TestClient(TestServer(app(session, local, False))) as viewer:
        watch = await connect(viewer, local)
        code = (await watch.receive_json())["code"]
        phone = await connect(sender, mobile)
        await phone.send_str(code)
        if await phone.receive_str() != "ready":
            raise RuntimeError("Pairing failed")
        await watch.receive_json()

        async def count():
            async for message in watch:
                if isinstance(message.data, bytes):
                    received[0] += 1
                elif "peak" in message.data:
                    received[1] += 1
                elif "motion" in message.data:
                    received[2] += 1
                elif "code" in message.data:
                    return

        task = asyncio.create_task(count())
        start = time.monotonic()
        try:
            for tick in range(seconds * 50):
                await asyncio.sleep(max(0, start + tick / 50 - time.monotonic()))
                if tick % 10 in (0, 3, 6):
                    await phone.send_bytes(video)
                await phone.send_bytes(audio)
                await phone.send_bytes(b"\x03" + json.dumps([tick * 20, 0, 1, 2, 3, 4, 5]).encode())
                if tick % 250 == 0:
                    await phone.send_str("ping")
                    if await phone.receive_str(timeout=3) != "pong":
                        raise RuntimeError("Missing acknowledgement")
            await phone.send_str("ping")
            await phone.receive_str(timeout=3)
            await asyncio.sleep(.15)
            await phone.close()
            await asyncio.wait_for(task, timeout=3)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        expected = [seconds * rate for rate in (15, 50, 50)]
        print("Video frames, audio blocks and motion events")
        print("Sent", expected, "received", received, "JPEG bytes/frame", len(video) - 1)
        if any(count < target * .95 for count, target in zip(received, expected)):
            raise RuntimeError("More than 5% of a stream missed the dashboard")


if __name__ == "__main__":
    asyncio.run(run())
