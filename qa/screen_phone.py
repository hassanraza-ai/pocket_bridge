"""A real receiver, two isolated Sway workspaces and a disposable emulator."""
import asyncio
import json
import os
import socket
import sys

from qa.usb_emulator import ADB, adb, default_route, ip
from qa.virtual_monitor import expect, window
from second_screen import jpeg, layout, outputs


async def test():
    assert os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("WLR_BACKENDS") == "headless"
    assert adb("get-serialno").strip().startswith("emulator-")
    before = layout(outputs())
    first, = before
    route = default_route()
    red = window(first, "dc2020")
    blue = receiver = handset = None
    parent, child = socket.socketpair()
    ip("link", "add", "pbdemo", "type", "dummy")
    try:
        ip("link", "set", "pbdemo", "up")
        ip("addr", "add", "192.168.42.10/24", "dev", "pbdemo")
        ip("route", "add", "default", "via", "192.168.42.1", "dev", "pbdemo", "metric", "32000")
        assert default_route() == route
        expect(lambda: jpeg(first), 0)
        receiver = await asyncio.create_subprocess_exec(
            sys.executable, "bridge.py", "--tether-interface", "pbdemo", "--desktop-fd", str(child.fileno()),
            pass_fds=(child.fileno(),), stdout=asyncio.subprocess.DEVNULL)
        child.close()
        reader, writer = await asyncio.open_connection(sock=parent)

        async def state():
            line = await asyncio.wait_for(reader.readline(), 30)
            if not line:
                raise AssertionError("Receiver exited")
            return json.loads(line)

        event = await state()
        while event["phase"] == "waiting":
            event = await state()
        assert event["phase"] == "pair" and not event.get("code")
        handset = await asyncio.create_subprocess_exec(
            *ADB, "shell", "am", "instrument", "-w", "-e", "display", "yes", "-e", "qr", event["qr"],
            "ai.hassanraza.pocketbridge.dev.test/androidx.test.runner.AndroidJUnitRunner",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        result = asyncio.create_task(handset.communicate())

        async def authorize():
            requested = False
            sent = 0
            nonlocal blue
            while True:
                event = await state()
                if event.get("ticket"):
                    writer.write(b"pair-accept " + event["ticket"].encode() + b"\n")
                    await writer.drain()
                if event.get("screenTicket") and not requested:
                    requested = True
                    assert layout(outputs()) == before
                    writer.write(b"allow-screen " + event["screenTicket"].encode() + b" wide\n")
                    await writer.drain()
                if event.get("screen") == "active":
                    assert requested and event["monitor"] != first
                    if not blue:
                        blue = window(event["monitor"], "2020dc")
                        expect(lambda: jpeg(first), 0)
                    sent = event["frames"]
                if requested and event["phase"] == "pair":
                    assert sent >= 3 and not event["displayWarning"]
                    print("Monitor stream ended after", sent, "frames")
                    return

        listener = asyncio.create_task(authorize())
        try:
            out, _ = await asyncio.wait_for(result, 80)
            if b"OK (2 tests)" not in out:
                for line in out.decode(errors="replace").splitlines():
                    if "CableTest.kt:" in line:
                        print(line[:120])
                raise AssertionError("Android display test failed")
            await asyncio.wait_for(listener, 5)
            assert layout(outputs()) == before and default_route() == route
            print("Android saw the independent blue window, rotated view and stopped sharing. Layout and route restored.")
        finally:
            listener.cancel()
            await asyncio.gather(listener, return_exceptions=True)
            writer.close()
            await writer.wait_closed()
    finally:
        child.close()
        parent.close()
        for process in (red, blue):
            if process and process.poll() is None:
                process.terminate()
                process.wait(timeout=5)
        for process in (handset, receiver):
            if process and process.returncode is None:
                try:
                    await asyncio.wait_for(process.wait(), 8)
                except TimeoutError:
                    process.kill()
                    await process.wait()
        ip("link", "del", "pbdemo")


if __name__ == "__main__":
    asyncio.run(test())
