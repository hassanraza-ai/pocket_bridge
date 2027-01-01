"""Run inside an isolated network namespace under Xvfb."""
import asyncio
import secrets
import tkinter as tk
from unittest.mock import AsyncMock

from aiohttp import ClientSession, web
from bridge import Session, app
from examples.instruments import Display, receive

LOCAL = "http://127.0.0.1:8765"
PHONE = "http://127.0.0.1:8766"


async def wait_for(window, condition):
    async with asyncio.timeout(5):
        while not condition():
            window.update()
            await asyncio.sleep(.02)


async def check():
    window = tk.Tk()
    session = Session(AsyncMock(), PHONE, secrets.token_hex(32))
    session.location_token = secrets.token_hex(32)
    runners = []
    try:
        for origin, port in ((LOCAL, 8765), (PHONE, 8766)):
            runner = web.AppRunner(app(session, origin, origin == PHONE))
            await runner.setup()
            runners.append(runner)
            await web.TCPSite(runner, "127.0.0.1", port).start()
        async with ClientSession() as client:
            async with client.ws_connect(PHONE + "/ws", origin=PHONE) as ws:
                await ws.send_str(session.code)
                assert await ws.receive_str(timeout=2) == "ready"
                for kind, key, peers, sample, moved, label in (
                    ("location", session.location_token, session.location_clients,
                     b'\x05[0,179.99,1000]', b'\x05[0,-179.99,1000]', "East 2224 m"),
                    ("motion", session.motion_token, session.motion_clients,
                     b'\x03[2,0,0,9.81,null,null,null]', b'\x03[4,1,0,1,null,null,null]', "X +45.0°"),
                ):
                    display = Display(window, kind)
                    task = asyncio.create_task(receive(display, key))
                    await wait_for(window, lambda: bool(peers))
                    await ws.send_bytes(sample)
                    await wait_for(window, lambda: display.reference is not None)
                    await ws.send_bytes(moved)
                    await wait_for(window, lambda: label in display.legend.cget("text"))
                    assert display.canvas.find_withtag("sample")
                    display.seen -= 30
                    display.expire()
                    assert display.reference is None and not display.canvas.find_withtag("sample")
                    await ws.send_bytes(('\n["' + kind + '",500,null]').encode())
                    await asyncio.wait_for(task, 3)
                    display.finish()
                    print(kind, "consumer, reference, stale clearing and revocation verified")
    finally:
        window.destroy()
        for runner in runners:
            await runner.cleanup()


asyncio.run(check())
