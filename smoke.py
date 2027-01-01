"""Browser integration test with fake Chromium devices and a loopback-only server."""
import asyncio
import ssl
import sys

from aiohttp import web
from playwright.async_api import async_playwright, expect

from bridge import Session, app
from outputs import Outputs


async def run():
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(*sys.argv[1:])
    phone = "https://127.0.0.1:8443"
    local = "http://127.0.0.1:8765"
    session = Session(Outputs(), phone)
    runners = []
    try:
        for origin, port, ctx in [(phone, 8443, tls), (local, 8765, None)]:
            runner = web.AppRunner(app(session, origin, ctx is not None))
            await runner.setup()
            runners.append(runner)
            await web.TCPSite(runner, "127.0.0.1", port, ssl_context=ctx).start()
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(args=["--use-fake-device-for-media-stream",
                                                     "--use-fake-ui-for-media-stream"])
            # Test-only certificate for this loopback server.
            desktop = await browser.new_page()
            sender = await browser.new_page(ignore_https_errors=True)
            for page in [desktop, sender]:
                page.on("pageerror", lambda err: print(err))
                page.on("console", lambda msg: print(msg.text) if msg.type == "error" else None)
            await desktop.goto(local)
            await expect(desktop.locator("#code")).to_be_visible()
            await sender.goto(phone)
            await sender.fill("#code", await desktop.inner_text("#code"))
            await sender.check("#mic")
            await sender.check("#motion")
            # Headless desktops have no physical motion sensors. Exercise both
            # outcomes in the synthetic phone page without changing the app.
            await sender.evaluate("""void Object.defineProperty(DeviceMotionEvent, 'requestPermission',
                {configurable: true, value: async () => 'denied'})""")
            await sender.click("#start")
            await expect(sender.locator("#status")).to_have_text("Motion access denied.")
            await expect(desktop.locator("#pair")).to_be_visible()
            await sender.evaluate("""void Object.defineProperty(DeviceMotionEvent, 'requestPermission',
                {configurable: true, value: async () => 'granted'})""")
            await sender.click("#start")
            await expect(sender.locator("#status")).to_have_text("Sharing with your computer")
            await desktop.wait_for_function("document.querySelector('#preview').naturalWidth === 640")
            await desktop.wait_for_function("document.querySelector('#level').value > 0")
            await sender.evaluate("""window.dispatchEvent(new DeviceMotionEvent('devicemotion',
                {accelerationIncludingGravity: {x: 1, y: 2, z: 3}}))""")
            await expect(desktop.locator("#acc")).to_contain_text("3.00")
            await desktop.click("#stop")
            await expect(sender.locator("#start")).to_be_visible()
            await expect(desktop.locator("#pair")).to_be_visible()
            await browser.close()
    finally:
        for runner in runners:
            await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(run())
