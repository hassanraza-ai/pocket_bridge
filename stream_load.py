"""Measure local transport using generated media. No browser, hardware or network uplink."""
import argparse
import asyncio
import io
import json
import math
import time

from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

from bridge import Session, app
from outputs import Outputs


def percentile(data, fraction):
    return round(sorted(data)[max(0, math.ceil(fraction * len(data)) - 1)], 3) if data else None


async def run(seconds=30, quality=75, hd=False):
    mobile, local = "https://127.0.0.1:8443", "http://127.0.0.1:8765"
    session = Session(Outputs(), mobile)
    buf = io.BytesIO()
    size = (1280, 720) if hd else (640, 480)
    Image.effect_noise(size, 42).convert("RGB").save(buf, "JPEG", quality=quality)
    jpeg = buf.getvalue()
    if len(jpeg) + 6 >= 512 * 1024:
        raise ValueError("Generated JPEG too large. Reduce --quality")
    period = 5 if hd else 10
    frames = (0, 2, 4) if hd else (0, 3, 6)
    # Put an opaque sequence number in a JPEG comment, a PCM peak or the
    # motion timestamp. A dropped packet cannot shift all later measurements.
    sent = {name: {} for name in ("video", "audio", "motion")}
    received = {name: {} for name in sent}
    payload_bytes = 0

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
                now = time.perf_counter()
                if isinstance(message.data, bytes):
                    name, seq = "video", int.from_bytes(message.data[6:8], "big")
                elif isinstance(message.data, str):
                    obj = json.loads(message.data)
                    if "code" in obj:
                        return
                    if "peak" in obj:
                        name, seq = "audio", round(obj["peak"] * 32768)
                    else:
                        name, seq = "motion", obj["motion"][0] // 20
                else:
                    raise RuntimeError("Dashboard socket failed")
                if seq not in sent[name] or seq in received[name]:
                    raise RuntimeError("Unexpected or duplicate packet")
                received[name][seq] = now

        task = asyncio.create_task(count())
        start = time.perf_counter()
        cpu = time.process_time()
        try:
            for tick in range(seconds * 50):
                await asyncio.sleep(max(0, start + tick / 50 - time.perf_counter()))
                seq = tick + 1
                packets = {}
                if tick % period in frames:
                    comment = b"\xff\xfe\x00\x04" + seq.to_bytes(2, "big")
                    packets["video"] = b"\x01" + jpeg[:2] + comment + jpeg[2:]
                packets["audio"] = b"\x02" + seq.to_bytes(2, "little") + bytes(1918)
                packets["motion"] = b"\x03" + json.dumps([seq * 20, 0, 1, 2, 3, 4, 5]).encode()
                for name, packet in packets.items():
                    sent[name][seq] = time.perf_counter()
                    payload_bytes += len(packet)
                    await phone.send_bytes(packet)
                if tick % 250 == 0:
                    await phone.send_str("ping")
                    if await phone.receive_str(timeout=3) != "pong":
                        raise RuntimeError("Missing acknowledgement")
            await phone.send_str("ping")
            if await phone.receive_str(timeout=3) != "pong":
                raise RuntimeError("Missing final acknowledgement")
            await asyncio.sleep(max(0, start + seconds - time.perf_counter()))
            elapsed = time.perf_counter() - start
            cpu = time.process_time() - cpu
            await asyncio.sleep(.15)
            await phone.close()
            await asyncio.wait_for(task, timeout=3)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        metrics = dict(seconds=round(elapsed, 3), jpeg_quality=quality, size=size,
                       payload_mbps=round(payload_bytes * 8 / 1e6 / elapsed, 3),
                       process_cpu_pct=round(cpu * 100 / elapsed, 2))
        for name, events in received.items():
            delay = [(at - sent[name][seq]) * 1000 for seq, at in events.items()]
            metrics[name] = dict(sent=len(sent[name]), received=len(events),
                                 dropped=len(sent[name]) - len(events),
                                 rate_hz=round(len(events) / elapsed, 2),
                                 p50_ms=percentile(delay, .50), p95_ms=percentile(delay, .95))
        gaps = [abs(at - received["audio"][seq]) * 1000
                for seq, at in received["video"].items() if seq in received["audio"]]
        metrics["matched_av"] = dict(pairs=len(gaps), p95_arrival_gap_ms=percentile(gaps, .95))
        print(json.dumps(metrics, indent=2))
        if any(len(received[k]) < len(sent[k]) * .95 for k in sent):
            raise RuntimeError("More than 5% of a stream missed the dashboard")
        return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--quality", type=int, default=75)
    parser.add_argument("--hd", action="store_true", help="1280 × 720 at 30 frames per second")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 600 or not 1 <= args.quality <= 95:
        parser.error("choose 1–600 seconds and JPEG quality 1–95")
    asyncio.run(run(args.seconds, args.quality, args.hd))
