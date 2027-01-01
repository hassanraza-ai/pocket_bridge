"""Exercise the installed test packages on a disposable, isolated Android emulator."""
import asyncio
import base64
import json
import io
from PIL import Image
import signal
import subprocess
import sys
import socket
import os
import urllib.request
import time

import aiohttp

ADB = ["adb", "-e"]
LOCAL = "http://127.0.0.1:8765"


def adb(*args):
    return subprocess.check_output([*ADB, *args], text=True, timeout=60)


async def exercise(usb, tether=False, resume=False):
    async with aiohttp.ClientSession() as client:
        for _ in range(80):
            try:
                ws = await client.ws_connect(LOCAL + "/ws", origin=LOCAL)
                break
            except aiohttp.ClientConnectorError:
                await asyncio.sleep(.25)
        else:
            raise RuntimeError("Desktop receiver did not start")
        async with ws:
            state = await ws.receive_json(timeout=5)
            mode, endpoint = ("usb", "127.0.0.1:8443/#usb1=") if usb else ("network", "192.168.42.10:8443/#pb1=")
            if tether:
                mode = "tether"
                endpoint = ("192.168.42.11" if resume else "192.168.42.10") + ":8443/#pbt1="
                assert state["remembered"] == resume
            assert state["transport"] == mode and state["pairing"].startswith("https://" + endpoint)
            assert ("tcp:8443 tcp:8443" in adb("reverse", "--list")) == usb
            code = state["code"]
            inputs = ["-e", "resume", "yes"] if resume else ["-e", "pair", state["pairing"], "-e", "code", code]
            if tether and not resume:
                async with client.get(LOCAL + "/address.png") as response:
                    assert response.status == 200
                    inputs += ["-e", "qr", base64.b64encode(await response.read()).decode("ascii")]
            process = await asyncio.create_subprocess_exec(
                *ADB, "shell", "am", "instrument", "-w", *inputs,
                "ai.hassanraza.pocketbridge.dev.test/androidx.test.runner.AndroidJUnitRunner",
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            rejected = connected = battery = stopped = False
            frames = audio = 0
            samples = 0
            revoked = None
            ready = False
            idle_at = None
            internet = None
            route = default_route() if tether else None

            async def observe():
                nonlocal samples, revoked
                nonlocal rejected, connected, battery, stopped, frames, ready, idle_at, internet, audio
                async for msg in ws:
                    if msg.type == aiohttp.WSMsgType.BINARY:
                        assert msg.data.startswith(b"\xff\xd8")
                        assert ready
                        if not frames:
                            with Image.open(io.BytesIO(msg.data)) as image:
                                assert image.size == (1280, 720)
                                image.load()
                        frames += 1
                        if tether and internet is None:
                            internet = asyncio.create_task(asyncio.to_thread(check_internet))
                    elif msg.type == aiohttp.WSMsgType.TEXT:
                        data = json.loads(msg.data)
                        rejected |= bool(data.get("rejected"))
                        connected |= "code" in data and data["code"] is None
                        if "code" in data and data["code"] is None:
                            if data["standby"]:
                                idle_at = time.monotonic()
                            else:
                                if resume:
                                    assert idle_at and time.monotonic() - idle_at > 1
                                ready = True
                        if "peak" in data:
                            assert ready
                            audio += 1
                        if "motion" in data:
                            assert ready and revoked is None
                            samples += 1
                        if data.get("sensorOff") == "motion":
                            revoked = audio
                        if "battery" in data:
                            assert ready
                            battery = True
                        if connected and data.get("code") and data["code"] != code:
                            stopped = True
                            return

            task = asyncio.create_task(observe())
            try:
                raw, _ = await asyncio.wait_for(process.communicate(), 110)
                output = raw.decode(errors="replace")
                if "OK (2 tests)" in output:
                    print("Android Keystore migration, revocation and recovery passed")
                else:
                    # Limit diagnostics to the synthetic test and omit UI dumps and pairing data.
                    for line in output.splitlines():
                        if any(tag in line for tag in ("Exception", "Error", "CableTest.kt", "TrustedPcTest.kt", "Missing status", "INSTRUMENTATION_FAILED")):
                            print(line[:220].replace(code, "[code]").replace(state["pairing"], "[address]"))
                    raise RuntimeError("Android instrumentation failed")
                if tether and not resume:
                    print("Dashboard QR decoded, scanner result handled, reachability and missing input prompts verified")
                await asyncio.wait_for(task, 8)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                print(dict(mode=mode, resumed=resume, idle=bool(idle_at), rejected=rejected, connected=connected, battery=battery, frames=frames, audio_blocks=audio, rotated=stopped))
            assert (resume or rejected) and connected and battery and frames > 0 and stopped
            if tether:
                if not resume:
                    assert audio > 0, "No Android microphone packets"
                    assert samples > 0 and revoked is not None and audio > revoked
                    print("Android motion samples", samples, "continued mic blocks after revocation", audio - revoked)
                assert internet and await internet and default_route() == route
                print("HTTPS request succeeded during camera streaming and primary route stayed unchanged")


def default_route():
    return subprocess.check_output(["ip", "route", "show", "default"], text=True).splitlines()[0]


def check_internet():
    with urllib.request.urlopen("https://github.com/robots.txt", timeout=8) as response:
        return response.status == 200 and bool(response.read(8))


def ip(*args):
    subprocess.run(["sudo", "ip", *args], check=True)


def simulate_tether():
    # Emulate the phone gateway on a disposable Linux VM. The emulator NAT needs
    # a test-only datagram relay to deliver datagrams to the Android app's UDP listener.
    before = default_route()
    ip("link", "add", "pbtest", "type", "veth", "peer", "name", "pbpeer")
    ip("link", "set", "pbpeer", "up")
    ip("link", "set", "pbtest", "up")
    proc = subprocess.Popen(["/usr/bin/pocketbridge", "--tether-interface", "pbtest"],
                            env=dict(os.environ, PATH="/nonexistent"))
    try:
        time.sleep(2)
        assert proc.poll() is None
        for n in (10, 11):
            ip("addr", "add", f"192.168.42.{n}/24", "dev", "pbtest")
            ip("route", "add", "default", "via", "192.168.42.1", "dev", "pbtest", "metric", "32000")
            ip("addr", "add", "192.168.42.1/32", "dev", "lo")
            assert default_route() == before
            asyncio.run(virtual_phone(n == 11))
            ip("addr", "del", "192.168.42.1/32", "dev", "lo")
            ip("route", "del", "default", "via", "192.168.42.1", "dev", "pbtest", "metric", "32000")
            ip("addr", "flush", "dev", "pbtest")
            time.sleep(4)
    finally:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=25)
        ip("link", "del", "pbtest")
        assert "tcp:8443" not in adb("reverse", "--list")
        assert default_route() == before


async def virtual_phone(resume):
    async def relay():
        loop = asyncio.get_running_loop()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as gateway:
            gateway.bind(("192.168.42.1", 38441))
            gateway.setblocking(False)
            guest = None
            while True:
                data, origin = await loop.sock_recvfrom(gateway, 512)
                if data == b"virtual-gateway":
                    guest = origin
                elif guest and data.startswith(b"pbt1|"):
                    assert origin[0] == "192.168.42.11"
                    print("Forwarding authenticated gateway announcement across emulator NAT")
                    await loop.sock_sendto(gateway, data, guest)
                    return

    task = asyncio.create_task(relay())
    try:
        await exercise(False, True, resume)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


if __name__ == "__main__":
    assert adb("get-serialno").strip().startswith("emulator-")
    assert "tcp:8443" not in adb("reverse", "--list")
    adb("shell", "pm", "grant", "ai.hassanraza.pocketbridge.dev", "android.permission.CAMERA")
    adb("shell", "pm", "grant", "ai.hassanraza.pocketbridge.dev", "android.permission.RECORD_AUDIO")
    if "--tether" in sys.argv:
        simulate_tether()
        sys.exit(0)
    usb = "--network" not in sys.argv
    args = ["--usb-emulator"] if usb else ["--bind", "192.168.42.10", "--ephemeral"]
    proc = subprocess.Popen(["/usr/bin/pocketbridge", *args])
    try:
        asyncio.run(exercise(usb))
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
        proc.wait(timeout=25)
        assert "tcp:8443" not in adb("reverse", "--list")
        print("No reverse mapping remains")
