"""Exercise the installed test packages on a disposable, isolated Android emulator."""
import asyncio
import json
import signal
import subprocess
import time

import aiohttp

ADB = ["adb", "-e"]
LOCAL = "http://127.0.0.1:8765"


def adb(*args):
    return subprocess.check_output([*ADB, *args], text=True, timeout=60)


async def exercise():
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
            assert state["transport"] == "usb" and state["pairing"].startswith("https://127.0.0.1:8443/#usb1=")
            assert "tcp:8443 tcp:8443" in adb("reverse", "--list")
            code = state["code"]
            process = await asyncio.create_subprocess_exec(
                *ADB, "shell", "am", "instrument", "-w", "-e", "pair", state["pairing"], "-e", "code", code,
                "ai.hassanraza.pocketbridge.dev.test/androidx.test.runner.AndroidJUnitRunner",
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            rejected = connected = battery = stopped = False
            frames = 0

            async def observe():
                nonlocal rejected, connected, battery, stopped, frames
                async for msg in ws:
                    if msg.type == aiohttp.WSMsgType.BINARY:
                        assert msg.data.startswith(b"\xff\xd8")
                        frames += 1
                    elif msg.type == aiohttp.WSMsgType.TEXT:
                        data = json.loads(msg.data)
                        rejected |= bool(data.get("rejected"))
                        connected |= "code" in data and data["code"] is None
                        battery |= "battery" in data
                        if connected and data.get("code") and data["code"] != code:
                            stopped = True
                            return

            task = asyncio.create_task(observe())
            try:
                raw, _ = await asyncio.wait_for(process.communicate(), 110)
                output = raw.decode(errors="replace")
                if "OK (1 test)" not in output:
                    # Limit diagnostics to the synthetic test and omit UI dumps and pairing data.
                    for line in output.splitlines():
                        if any(tag in line for tag in ("Exception", "Error", "CableTest.kt", "Missing status", "INSTRUMENTATION_FAILED")):
                            print(line[:220].replace(code, "[code]").replace(state["pairing"], "[address]"))
                    raise RuntimeError("Android instrumentation failed")
                await asyncio.wait_for(task, 8)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                print(dict(rejected=rejected, connected=connected, battery=battery, frames=frames, rotated=stopped))
            assert rejected and connected and battery and frames > 0 and stopped


if __name__ == "__main__":
    assert adb("get-serialno").strip().startswith("emulator-")
    assert "tcp:8443" not in adb("reverse", "--list")
    adb("shell", "pm", "grant", "ai.hassanraza.pocketbridge.dev", "android.permission.CAMERA")
    proc = subprocess.Popen(["/usr/bin/pocketbridge", "--usb-emulator"])
    try:
        asyncio.run(exercise())
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
        proc.wait(timeout=25)
        assert "tcp:8443" not in adb("reverse", "--list")
        print("USB mapping released")
