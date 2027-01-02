"""Test phone playback and approved mouse and keyboard in an isolated Linux VM."""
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


async def exercise(window=None, radios=False, document=False, parcel=None, slides=False):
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
        if window is None and not radios and not document and not parcel:
            writer.write(b"pair-manual\n")
            await writer.drain()
            while not data.get("code"):
                data = await state()
        from PIL import Image
        import io
        png = base64.b64decode(data["qr"])
        assert Image.open(io.BytesIO(png)).width > 100
        pair = subprocess.check_output(["zbarimg", "--quiet", "--raw", "-"], input=png).decode().strip()
        pair = pair.splitlines()[-1]
        kind = "slides" if slides else "document" if document else "radios" if radios else "remote"
        inputs = (["-e", kind, "yes", "-e", "qr", data["qr"]] if document or radios or window is not None else
                  ["-e", "speaker", "yes", "-e", "pair", pair, "-e", "code", data["code"]])
        if parcel:
            inputs = ["-e", "parcel", parcel, "-e", "qr", data["qr"]]
        assert pair.startswith(data["address"] + "/#pbt1=")
        run = await asyncio.create_subprocess_exec(*ADB, "shell", "am", "instrument", "-w",
            *inputs,
            "ai.hassanraza.pocketbridge.dev.test/androidx.test.runner.AndroidJUnitRunner",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        result = asyncio.create_task(run.communicate())
        if parcel:
            from pathlib import Path
            payload = bytes(i % 251 for i in range(131089))
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "selected.bin"
                if parcel == "download":
                    path.write_bytes(payload)

                async def exchange():
                    acted = False
                    while True:
                        event = await state()
                        if event.get("ticket"):
                            writer.write(b"pair-accept " + event["ticket"].encode() + b"\n")
                            await writer.drain()
                        info = event.get("parcel")
                        if not info:
                            continue
                        if info["phase"] == "done":
                            if parcel == "upload":
                                assert path.read_bytes() == payload
                            return
                        if acted:
                            continue
                        if parcel == "upload":
                            if info["phase"] != "review":
                                continue
                            assert info["item"]["size"] == len(payload) and not path.exists()
                            action, value = "accept", str(path)
                        elif parcel == "download":
                            action, value = "file", str(path)
                        else:
                            action, value = "text", "Selected text only"
                        request = dict(ticket=info["ticket"], action=action, value=value)
                        writer.write(b"parcel " + json.dumps(request).encode() + b"\n")
                        await writer.drain()
                        acted = True

                checker = asyncio.create_task(exchange())
                try:
                    out, _ = await asyncio.wait_for(result, 70)
                    if b"OK (2 tests)" not in out:
                        for line in out.decode(errors="replace").splitlines():
                            if "CableTest.kt:" in line or "FileExchange.kt:" in line:
                                print(line[:120])
                        raise AssertionError("Android transfer failed " + parcel)
                    await asyncio.wait_for(checker, 5)
                    print("Approved transfer verified", parcel, flush=True)
                    return
                finally:
                    checker.cancel()
                    await asyncio.gather(checker, return_exceptions=True)
        if document:
            async def document_check():
                frames = []
                audio = set()
                while True:
                    event = await state()
                    if event.get("ticket"):
                        writer.write(b"pair-accept " + event["ticket"].encode() + b"\n")
                        await writer.drain()
                    if not event.get("jpeg"):
                        continue
                    image = base64.b64decode(event["jpeg"])
                    assert Image.open(io.BytesIO(image)).size == (1280, 720)
                    if event.get("document") == "frozen":
                        frames.append(image)
                        audio.add(event["arrivals"].get("audio"))
                    elif frames and event.get("document") == "live":
                        assert len(frames) >= 4 and len(set(frames[1:])) == 1
                        assert len(audio) >= 2
                        return
            checker = asyncio.create_task(document_check())
            try:
                out, _ = await asyncio.wait_for(result, 65)
                if b"OK (2 tests)" not in out:
                    for line in out.decode(errors="replace").splitlines():
                        if "CableTest.kt:" in line:
                            print(line[:120].replace(data["qr"], "[qr]"))
                    raise AssertionError("Android document camera check failed")
                await asyncio.wait_for(checker, 5)
                print("Document rotation, crop, repeated 720p page, audio arrivals and resume passed", flush=True)
                return
            finally:
                checker.cancel()
                await asyncio.gather(checker, return_exceptions=True)
        if radios:
            async def radio_check():
                requested = False
                while True:
                    event = await state()
                    if event.get("ticket"):
                        writer.write(b"pair-accept " + event["ticket"].encode() + b"\n")
                        await writer.drain()
                    status = event.get("radios")
                    if not status:
                        continue
                    assert status["hotspot"] == "unknown" and not status["devices"]
                    assert not any(event["delivered"].values())
                    if status["state"] in ("unsupported", "denied") and status.get("reporting"):
                        assert status["reporting"] == "legacy"
                        return status["state"]
                    if status["state"] == "ready" and not requested:
                        writer.write(b"radios " + status["ticket"].encode() + b" scan\n")
                        requested = True
                        await writer.drain()
            checker = asyncio.create_task(radio_check())
            try:
                out, _ = await asyncio.wait_for(result, 60)
                if b"OK (2 tests)" not in out:
                    for line in out.decode(errors="replace").splitlines():
                        if "CableTest.kt:" in line:
                            print(line[:120].replace(data["qr"], "[qr]"))
                    raise AssertionError("Android radio check failed")
                reason = await asyncio.wait_for(checker, 5)
                print("Android radio session, no capture, hotspot unknown and BLE", reason, flush=True)
                return
            finally:
                checker.cancel()
                await asyncio.gather(checker, return_exceptions=True)
        if window is not None:
            async def authorize():
                while True:
                    event = await state()
                    if event.get("ticket"):
                        assert len(event["compare"]) == 6 and not event.get("code")
                        writer.write(b"pair-accept " + event["ticket"].encode() + b"\n")
                        await writer.drain()
                    if event.get("input") == kind:
                        assert len(event["permission"]) == 24 and event["inputState"] == "pending"
                        if not slides:
                            assert event["expected"] == ["audio"]
                            await asyncio.sleep(1.8)  # let status polling run during a real mic stream
                        writer.write(b"allow-input " + kind.encode() + b" " + event["permission"].encode() + b"\n")
                        await writer.drain()
                        while True:
                            current = await state()
                            if current.get("inputState") == "active":
                                if slides or "audio" in current["arrivals"]:
                                    assert "video" not in current["arrivals"]
                                    if slides:
                                        return
                                    break
                        # Same phone connection. No second scan or pairing approval.
                        phase = "stop"
                        while True:
                            current = await state()
                            assert current["phase"] in ("live", "standby")
                            if current["phase"] == "standby":
                                assert not current["expected"] and not current["arrivals"]
                                assert not current.get("input") and not current.get("permission")
                                if phase == "stop":
                                    phase = "mic"
                                elif phase == "audio":
                                    phase = "game"
                            elif phase == "mic" and "audio" in current["arrivals"]:
                                assert current["expected"] == ["audio"] and not current.get("input")
                                assert "video" not in current["arrivals"]
                                start_audio = current["arrivals"]["audio"]
                                phase = "background"
                            elif phase == "background" and current["arrivals"].get("audio", 0) - start_audio > 1.6:
                                assert not current.get("input") and "video" not in current["arrivals"]
                                print("Background microphone arrivals continued on the same socket", flush=True)
                                phase = "audio"
                            elif phase == "game" and current.get("input") == "game":
                                assert len(current["permission"]) == 24 and not current["arrivals"]
                                print("One scan: controls + mic, mic alone, fresh gamepad request", flush=True)
                                return
            permit = asyncio.create_task(authorize())
            async with asyncio.timeout(85):
                while not result.done():
                    window.update()
                    await asyncio.sleep(.02)
            window.update()
            if not permit.done():
                permit.cancel()
                raise AssertionError("No combined input request from Android")
            permit.result()
            out, _ = result.result()
            if b"OK (2 tests)" not in out:
                for line in out.decode(errors="replace").splitlines():
                    if "CableTest.kt:" in line or "TypingPanel.kt:" in line:
                        print(line[:160].replace(data["qr"], "[qr]").replace(pair, "[address]"))
                raise AssertionError("Android input check failed")
            return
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
                adb("shell", "pm", "grant", "ai.hassanraza.pocketbridge.dev", "android.permission.POST_NOTIFICATIONS")
                asyncio.run(exercise())
                asyncio.run(exercise(radios=True))
                asyncio.run(exercise(document=True))
                for action in ("upload", "download", "text"):
                    asyncio.run(exercise(parcel=action))
                import tkinter as tk
                window = tk.Tk()
                window.geometry("500x200+100+100")
                entry = tk.Entry(window)
                entry.pack(fill="both", expand=True)
                clicks, submitted = [], []
                entry.bind("<Button-1>", lambda _: clicks.append(True))
                entry.bind("<Return>", lambda _: submitted.append(entry.get() == "Bridge 7!"))
                window.update()
                entry.focus_force()
                entry.event_generate("<Motion>", warp=True, x=120, y=50)
                window.update()
                try:
                    keys = []
                    entry.bind("<KeyPress>", lambda ev: keys.append(ev.keysym))
                    asyncio.run(exercise(window, slides=True))
                    assert keys == ["Next", "Prior", "b", "Escape"], "Unexpected slide keys"
                    print("Verified four approved slide keys with no typing grant", flush=True)
                    entry.unbind("<KeyPress>")
                    entry.delete(0, "end")
                    asyncio.run(exercise(window))
                    assert clicks == [True], "Tap did not click the test entry exactly once"
                    assert submitted == [True], "Text or explicit Enter did not reach the test entry"
                    print("Android tap, draft and explicit Enter received in independent Linux app", flush=True)
                finally:
                    window.destroy()
            finally:
                subprocess.run(["pulseaudio", "--kill"], check=False)
    finally:
        ip("link", "del", "pbspk")
        assert default_route() == before


if __name__ == "__main__":
    main()
