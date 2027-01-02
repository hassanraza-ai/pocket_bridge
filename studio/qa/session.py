"""Connect the built APK to a real Rust-backed receiver with virtual outputs."""
import asyncio
import sys
import json
from android import adb, click, nodes
import re
import time

def enter(value):
    try:
        adb("shell", "input", "text", value)
    except Exception:
        raise AssertionError("Could not enter temporary emulator input") from None


def focus_input():
    # Hints on protected Android text inputs may be hidden from accessibility.
    for _ in range(4):
        fields = [node for node in nodes() if node.get("class") == "android.widget.EditText"]
        if len(fields) == 1:
            a, b, c, d = map(int, re.findall(r"\d+", fields[0].get("bounds")))
            adb("shell", "input", "tap", str((a+c)//2), str((b+d)//2))
            time.sleep(.5)
            return
    raise AssertionError("Expected a single native input field")


def battery():
    click("Open device picker", True)
    click("Battery", True)
    click("Apply selection (1)")


def start(url, code):
    adb("shell", "am", "force-stop", "ai.hassanraza.pocketbridge.studio")
    adb("shell", "am", "start", "-W", "-n", "ai.hassanraza.pocketbridge.studio/ai.hassanraza.pocketbridge.MainActivity")
    click("Link your computer", inspect_only=True)
    click("Enter QR address manually", True)
    click("Use only your own desktop address", inspect_only=True)
    focus_input()
    enter(url)
    click("Use address")
    battery()
    click("Start sharing")
    click("Enter the PC code", inspect_only=True)
    focus_input()
    enter(code)
    click("Continue")


async def exercise():
    assert adb("get-serialno").strip().startswith(b"emulator-")
    proc = await asyncio.create_subprocess_exec(sys.argv[1], "--emulator",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, limit=2000000)

    async def view(phase, reading=""):
        async with asyncio.timeout(20):
            while True:
                line = await proc.stdout.readline()
                assert line
                data = json.loads(line)
                if data["phase"] == phase and reading in data.get("readings", ""):
                    return data

    adb("reverse", "tcp:8443", "tcp:8443")
    try:
        pair = await view("pair")
        await asyncio.to_thread(start, pair["address"], pair["manual"])
        await view("live", "Battery")
        await asyncio.to_thread(click, "Sensors", False, True)
        await asyncio.to_thread(click, "Stop sharing")
        await view("standby")
        await asyncio.to_thread(click, "Ready to share", False, True)
        await asyncio.to_thread(battery)
        await asyncio.to_thread(click, "Start sharing")
        await view("live", "Battery")
        for attempt in range(2):
            await asyncio.to_thread(click, "Stop sharing")
            await view("standby")
            await asyncio.to_thread(click, "Ready to share", False, True)
            await asyncio.to_thread(click, "Open device picker", True)
            await asyncio.to_thread(click, "Mouse & keys", True)
            await asyncio.to_thread(click, "Apply selection (2)")
            await asyncio.to_thread(click, "Start sharing")
            requested = False
            async with asyncio.timeout(18):
                while True:
                    state = await view("live")
                    if "allow_input" in state["buttons"] and not requested:
                        assert attempt == 0, "Repeated permission request"
                        requested = True
                        proc.stdin.write(f"PB1:ui/{state['revision']}/allow_input/0\n".encode())
                    if state.get("input", "").endswith("· active"):
                        break
            assert requested == (attempt == 0)
            await asyncio.to_thread(click, "Left click", False, True)
            await asyncio.to_thread(click, "Enter", True)
            await asyncio.to_thread(click, "Sent to focused window", True, True)
            adb("shell", "input", "swipe", "450", "850", "450", "1750", "400")
        print("Flutter input received a keyboard acknowledgement before and after same-session reuse")
        await asyncio.to_thread(click, "Disconnect")
        await view("pair")
        print("APK and standalone receiver verified battery, idle, resume and disconnect")
    finally:
        proc.stdin.close()
        adb("reverse", "--remove", "tcp:8443")
        adb("shell", "rm", "-f", "/sdcard/picker.xml")
        await asyncio.wait_for(proc.wait(), 8)


asyncio.run(exercise())
