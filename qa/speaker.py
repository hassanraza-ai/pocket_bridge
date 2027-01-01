"""Exercise real Linux playback servers using an isolated synthetic test tone."""
import asyncio
import math
import struct
import subprocess
import time
from unittest.mock import AsyncMock

from outputs import pulse
from phone_speaker import Speaker, SIZE

TONE = b"".join(struct.pack("<hh", int(10000 * math.sin(i * math.tau / 96)), 0)
                for i in range(960))


def names():
    return [line.split()[1] for line in pulse("list", "short", "sinks").splitlines()]


async def check():
    guard = pulse("load-module", "module-null-sink", "sink_name=pb_test_guard")
    pulse("set-default-sink", "pb_test_guard")
    speaker = Speaker()
    ws = AsyncMock()
    ws.closed = False
    writer = None
    try:
        assert speaker.request() and not speaker.request()
        ticket = speaker.ticket
        assert not speaker.approve("0", ws)
        assert not any(n.startswith("pb_phone_") for n in names())
        assert speaker.approve(ticket, ws) and not speaker.approve(ticket, ws)
        async with asyncio.timeout(10):
            while speaker.phase == "starting":
                await asyncio.sleep(.03)
        assert speaker.phase == "active", speaker.phase
        ws.send_str.assert_awaited_once_with("speaker:on")
        target, = (n for n in names() if n.startswith("pb_phone_"))
        assert pulse("get-default-sink") == "pb_test_guard"
        writer = await asyncio.create_subprocess_exec("pacat", "--playback", "--raw",
            "--format=s16le", "--channels=2", "--rate=48000", "--latency-msec=50",
            "--device=" + target, stdin=asyncio.subprocess.PIPE)
        start = time.monotonic()
        for i in range(160):
            writer.stdin.write(TONE)
            await writer.stdin.drain()
            await asyncio.sleep(max(0, start + (i+1) * .02 - time.monotonic()))
        frames = 0
        for call in ws.send_bytes.await_args_list:
            packet, = call.args
            assert packet[0] == 8 and len(packet) == SIZE + 1
            samples = struct.unpack("<1920h", packet[1:])
            if max(samples[::2]) > 7500 and max(map(abs, samples[1::2])) < 100:
                frames += 1
        print("Stereo tone blocks", frames, "sent", speaker.sent, "drops", speaker.dropped, flush=True)
        assert frames >= 110, frames
    finally:
        if writer and writer.returncode is None:
            writer.terminate()
            await writer.wait()
        await speaker.stop()
        assert not any(n.startswith("pb_phone_") for n in names())
        assert pulse("get-default-sink") == "pb_test_guard"
        pulse("unload-module", guard)
    assert not speaker.approve(ticket, ws)
    print("Default unchanged, sink removed, stale approval rejected")


if __name__ == "__main__":
    asyncio.run(check())
