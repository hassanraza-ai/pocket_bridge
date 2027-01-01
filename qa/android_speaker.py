"""Send synthetic stereo PCM from the installed Linux receiver to the Android APK."""
import asyncio
import base64
import json
import math
import os
import socket
import struct
import subprocess
import tempfile

from usb_emulator import ADB, adb, default_route, ip

TONE = b"".join(struct.pack("<hh", int(9000 * math.sin(i * math.tau/96)), 0) for i in range(960))


def pulse(*args):
    return subprocess.check_output(["pactl", *args], text=True).strip()


def sinks():
    return [s.split()[1] for s in pulse("list", "short", "sinks").splitlines()
            if s.split()[1].startswith("pb_phone_")]


async def stream():
    target, = sinks()
    proc = await asyncio.create_subprocess_exec("pacat", "--playback", "--raw", "--rate=48000",
        "--channels=2", "--format=s16le", "--latency-msec=50", "--device=" + target,
        stdin=asyncio.subprocess.PIPE)
    try:
        while True:
            proc.stdin.write(TONE)
            await proc.stdin.drain()
            await asyncio.sleep(.019)
    finally:
        if proc.returncode is None:
            proc.terminate()
        await proc.wait()


async def exercise():
    local, child = socket.socketpair()
    try:
        proc = await asyncio.create_subprocess_exec("/usr/bin/pocketbridge", "--tether-interface",
            "pbspk", "--desktop-fd", str(child.fileno()), pass_fds=(child.fileno(),))
    finally:
        child.close()
    reader, writer = await asyncio.open_connection(sock=local)
    tone = None
    async def state():
        line = await asyncio.wait_for(reader.readline(), 30)
        assert line
        return json.loads(line)
    try:
        data = await state()
        while data["phase"] == "waiting":
            data = await state()
        assert data["phase"] == "pair"
        # Use this session's pinned address. QR decoding is covered separately.
        from PIL import Image
        import io
        png = base64.b64decode(data["qr"])
        assert Image.open(io.BytesIO(png)).width > 100
        pair = subprocess.check_output(["zbarimg", "--quiet", "--raw", "-"], input=png).decode().strip()
        assert pair.startswith(data["address"] + "/#pbt1=")
        run = await asyncio.create_subprocess_exec(*ADB, "shell", "am", "instrument", "-w",
            "-e", "speaker", "yes", "-e", "pair", pair, "-e", "code", data["code"],
            "ai.hassanraza.pocketbridge.dev.test/androidx.test.runner.AndroidJUnitRunner",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        result = asyncio.create_task(run.communicate())
        async def approve():
            while True:
                message = await state()
                if message.get("speaker") == "requested":
                    assert not sinks()
                    writer.write(b"allow-speaker " + message["speakerTicket"].encode() + b"\n")
                    await writer.drain()
                    break
            while True:
                message = await state()
                if message.get("speaker") == "active":
                    return
                assert message["phase"] == "live" and message.get("speaker") != "failed"
        approved = asyncio.create_task(approve())
        done, _ = await asyncio.wait([approved, result], timeout=60, return_when=asyncio.FIRST_COMPLETED)
        if approved in done:
            approved.result()
            tone = asyncio.create_task(stream())
        else:
            approved.cancel()
        out, _ = await asyncio.wait_for(result, 45)
        if b"OK (2 tests)" not in out:
            for line in out.decode(errors="replace").splitlines():
                if "CableTest.kt:" in line or "PhoneAudio.kt:" in line:
                    print(line[:160].replace(data["code"], "[code]").replace(pair, "[address]"))
            raise AssertionError("Android speaker check failed")
        assert tone
        for _ in range(40):
            if not sinks():
                break
            await asyncio.sleep(.1)
        assert not sinks() and pulse("get-default-sink") == "speaker_guard"
        print("APK wrote nonzero stereo audio to AudioTrack, mute and cleanup passed", flush=True)
    finally:
        if tone:
            tone.cancel()
            await asyncio.gather(tone, return_exceptions=True)
        writer.close()
        await asyncio.wait_for(proc.wait(), 12)


def main():
    assert adb("get-serialno").strip().startswith("emulator-")
    before = default_route()
    ip("link", "add", "pbspk", "type", "dummy")
    try:
        ip("link", "set", "pbspk", "up")
        ip("addr", "add", "192.168.42.10/24", "dev", "pbspk")
        ip("route", "add", "default", "via", "192.168.42.1", "dev", "pbspk", "metric", "32000")
        assert default_route() == before
        with tempfile.TemporaryDirectory() as runtime:
            os.environ["XDG_RUNTIME_DIR"] = runtime
            subprocess.run(["pulseaudio", "--daemonize=yes", "--exit-idle-time=-1", "-n",
                            "-L", "module-native-protocol-unix"], check=True)
            try:
                pulse("load-module", "module-null-sink", "sink_name=speaker_guard")
                pulse("set-default-sink", "speaker_guard")
                asyncio.run(exercise())
            finally:
                subprocess.run(["pulseaudio", "--kill"], check=False)
    finally:
        ip("link", "del", "pbspk")
        assert default_route() == before


if __name__ == "__main__":
    main()
