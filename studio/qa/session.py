"""Connect the built APK to a real Rust-backed receiver with virtual outputs."""
import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock

from aiohttp import web
from android import adb, click

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from bridge import Session, app, pairing_url
from identity import temporary_context


def enter(value):
    try:
        adb("shell", "input", "text", value)
    except Exception:
        raise AssertionError("Could not enter temporary emulator input") from None


def battery():
    click("Open device picker", True)
    click("Battery", True)
    click("Apply selection (1)")


def start(url, code):
    adb("shell", "am", "force-stop", "ai.hassanraza.pocketbridge.studio")
    adb("shell", "am", "start", "-W", "-n", "ai.hassanraza.pocketbridge.studio/ai.hassanraza.pocketbridge.MainActivity")
    click("Link your computer", inspect_only=True)
    click("Enter QR address manually", True)
    click("Full address including fingerprint")
    enter(url)
    click("Use address")
    battery()
    click("Start sharing")
    click("16-character code from your PC")
    enter(code)
    click("Continue")


async def wait_for(check):
    for _ in range(150):
        if check():
            return
        await asyncio.sleep(.1)
    raise AssertionError("Session did not reach expected state")


async def exercise():
    assert adb("get-serialno").strip().startswith(b"emulator-")
    origin = "https://127.0.0.1:8443"
    tls, pem = temporary_context("127.0.0.1", usb=True)
    session = Session(AsyncMock(), origin)
    session.native_input = True
    session.transport = "usb"
    url = pairing_url(origin, pem).replace("/#pb1=", "/#usb1=")
    runner = web.AppRunner(app(session, origin, True), access_log=None, shutdown_timeout=2)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 8443, ssl_context=tls).start()
    adb("reverse", "tcp:8443", "tcp:8443")
    try:
        await asyncio.to_thread(start, url, session.code)
        await wait_for(lambda: "battery" in session.readings.last)
        first = session.sender
        await asyncio.to_thread(click, "Sensors", False, True)
        await asyncio.to_thread(click, "Stop sharing")
        await wait_for(lambda: session.standby and not session.readings.last)
        await asyncio.to_thread(click, "Ready to share", False, True)
        await asyncio.to_thread(battery)
        await asyncio.to_thread(click, "Start sharing")
        await wait_for(lambda: not session.standby and "battery" in session.readings.last)
        assert first is session.sender and first is not None
        await asyncio.to_thread(click, "Disconnect")
        await wait_for(lambda: session.sender is None and not session.readings.last)
        print("APK and Rust receiver verified battery, idle, same-socket resume and disconnect")
    finally:
        adb("reverse", "--remove", "tcp:8443")
        adb("shell", "rm", "-f", "/sdcard/picker.xml")
        await runner.cleanup()


asyncio.run(exercise())
