"""Browser integration test with fake Chromium devices and a loopback-only server."""
import asyncio
import ssl
import sys
import math
import re
import struct
import tempfile
import wave
from pathlib import Path
from unittest.mock import Mock

from aiohttp import web
from playwright.async_api import async_playwright, expect

from bridge import Session, app, pairing_url
from outputs import Outputs


async def run():
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(*sys.argv[1:])
    phone = "https://127.0.0.1:8443"
    local = "http://127.0.0.1:8765"
    pointer = Mock()
    gamepad = Mock()
    session = Session(Outputs(), phone, pointer=lambda: pointer, files=True, display=True,
                      gamepad=lambda: gamepad)
    session.qr_url = pairing_url(phone, Path(sys.argv[1]).read_text())
    runners = []
    audio = tempfile.TemporaryDirectory()
    tone = Path(audio.name) / "input.wav"
    with wave.open(str(tone), "wb") as wav:
        wav.setparams((1, 2, 48000, 0, "NONE", ""))
        wav.writeframes(b"".join(struct.pack("<h", round(9000 * math.sin(i * math.tau / 120)))
                                 for i in range(48000)))
    try:
        for origin, port, ctx in [(phone, 8443, tls), (local, 8765, None)]:
            runner = web.AppRunner(app(session, origin, ctx is not None))
            await runner.setup()
            runners.append(runner)
            await web.TCPSite(runner, "127.0.0.1", port, ssl_context=ctx).start()
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(args=["--use-fake-device-for-media-stream",
                                                     "--use-fake-ui-for-media-stream",
                                                     f"--use-file-for-fake-audio-capture={tone}"])
            # Test-only certificate for this loopback server.
            desktop = await browser.new_page()
            sender = await browser.new_page(ignore_https_errors=True, is_mobile=True,
                                            has_touch=True, viewport={"width": 360, "height": 640})
            for page in [desktop, sender]:
                page.on("pageerror", lambda err: print(err))
                page.on("console", lambda msg: print(msg.text) if msg.type == "error" else None)
            await desktop.goto(local)
            await expect(desktop.locator("#code")).to_be_visible()
            await expect(desktop.locator("#route")).to_have_text("LOCAL NETWORK")
            await desktop.click("#manual summary")
            await expect(desktop.locator("#payload")).to_have_value(session.qr_url)
            await desktop.click("#manual summary")
            await expect(desktop.locator("#address")).not_to_have_js_property("naturalWidth", 0)
            await sender.add_init_script("""
              Object.defineProperty(navigator, 'getBattery', {
                value: async () => ({level: 0.75, charging: true})
              });
              Object.defineProperty(navigator, 'geolocation', {value: {
                watchPosition(callback) {
                  window.watching = true;
                  callback({ coords: { latitude: 12.3425, longitude: -50.126, accuracy: 5 } });
                  return 0;
                },
                clearWatch(id) { if (id === 0) window.watching = false; }
              }});
            """)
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
            await expect(desktop.locator("#preview")).to_have_js_property("naturalWidth", 640)
            await expect(desktop.locator("#level")).not_to_have_js_property("value", 0)
            await expect(desktop.locator("#payload")).to_have_value("")
            await sender.evaluate("""window.dispatchEvent(new DeviceMotionEvent('devicemotion',
                {accelerationIncludingGravity: {x: 1, y: 2, z: 3}}))""")
            await expect(desktop.locator("#acc")).to_contain_text("3.00")
            await expect(desktop.locator("#plot")).to_be_visible()
            await desktop.select_option("#traceMode", "4")
            await expect(desktop.locator("#axis0")).to_have_text("Alpha")
            await expect(sender.locator("#stop")).to_be_in_viewport()
            await expect(sender.locator("#settings")).to_be_hidden()
            await sender.evaluate("window.captured = document.querySelector('#preview').srcObject.getTracks()")
            await expect(desktop.locator("#fps")).to_have_text(re.compile(r"[1-9]\d*\.\d"))
            await desktop.click("#stop")
            await expect(sender.locator("#start")).to_be_visible()
            await expect(desktop.locator("#pair")).to_be_visible()
            assert await sender.evaluate("captured.every(t => t.readyState === 'ended')")
            await expect(desktop.locator("#plot")).to_be_hidden()
            await sender.fill("#code", await desktop.inner_text("#code"))
            await sender.uncheck("#motion")
            await sender.uncheck("#mic")
            await sender.uncheck("#camera")
            await sender.check("#geo")
            await sender.check("#battery")
            await sender.tap("#start")
            await expect(desktop.locator("#location")).to_have_text("12.34000, -50.13000 · ±1000 m")
            await expect(desktop.locator("#battery")).to_have_text("75% · Charging")
            await sender.tap("#stop")
            await expect(desktop.locator("#pair")).to_be_visible()
            await expect(desktop.locator("#location")).to_have_text("")
            await expect(desktop.locator("#battery")).to_have_text("")
            assert await sender.evaluate("window.watching === false")
            await expect(sender.locator("#geo")).not_to_be_checked()
            await expect(sender.locator("#battery")).not_to_be_checked()
            await sender.fill("#code", await desktop.inner_text("#code"))
            await sender.check("#files")
            content = bytes(range(256)) * 257
            await sender.set_input_files("#earlyPicker", {
                "name": "example.bin", "mimeType": "application/octet-stream", "buffer": content})
            await sender.tap("#start")
            await expect(sender.locator("#fileStatus")).to_contain_text("example.bin")
            await sender.tap("#offer")
            await expect(sender.locator("#fileStatus")).to_contain_text("Waiting for approval")
            await expect(desktop.locator("#fileStatus")).to_contain_text("example.bin")
            await expect(desktop.locator("#save")).to_be_hidden()
            await desktop.click("#accept")
            await expect(desktop.locator("#save")).to_be_visible()
            async with desktop.expect_download() as saved:
                await desktop.click("#save")
            download = await saved.value
            assert download.suggested_filename == "example.bin"
            assert (await download.path()).read_bytes() == content
            await sender.tap("#stop")
            await expect(desktop.locator("#pair")).to_be_visible()
            await expect(desktop.locator("#transfer")).to_be_hidden()
            await sender.fill("#code", await desktop.inner_text("#code"))
            await sender.check("#touch")
            await sender.tap("#start")
            await expect(desktop.locator("#allow")).to_be_visible()
            await expect(sender.locator("#pad")).to_be_hidden()
            await desktop.click("#allow")
            await sender.tap("#left")
            async with asyncio.timeout(3):
                while not pointer.apply.called:
                    await asyncio.sleep(.025)
            pointer.apply.assert_called_once_with(2, 0, 0)
            await asyncio.sleep(.1)
            await sender.evaluate("""() => {
                const pad = document.querySelector("#surface");
                const speed = document.querySelector("#padSpeed");
                speed.value = 2;
                speed.dispatchEvent(new Event("input"));
                const currentTarget = {setPointerCapture: () => {}};
                function finger(pointerId, clientX, clientY) {
                    return {pointerId, clientX, clientY, currentTarget};
                }
                pad.onpointerdown(finger(1, 10, 10));
                pad.onpointermove(finger(1, 19, 6));
                pad.onpointerdown(finger(2, 50, 50));
                pad.onpointermove(finger(2, 50, 100));
                pad.onpointercancel(finger(1, 19, 6));
                pad.onpointermove(finger(2, 70, 100));
            }""")
            async with asyncio.timeout(3):
                while pointer.apply.call_count < 3:
                    await asyncio.sleep(.025)
            assert [c.args for c in pointer.apply.call_args_list] == [(2, 0, 0), (0, 18, -8), (1, 0, -1)]
            await desktop.click("#deny")
            await expect(sender.locator("#start")).to_be_visible()
            await expect(desktop.locator("#pair")).to_be_visible()
            await sender.fill("#code", await desktop.inner_text("#code"))
            await sender.check("#game")
            await sender.tap("#start")
            await expect(desktop.locator("#prompt")).to_contain_text("gamepad")
            await expect(sender.locator("#controller")).to_be_hidden()
            await desktop.click("#allow")
            await sender.tap('[data-key="1"]')
            async with asyncio.timeout(3):
                while not any(c.args == (1, 0, 0) for c in gamepad.apply.call_args_list):
                    await asyncio.sleep(.025)
                while gamepad.apply.call_args.args != (0, 0, 0):
                    await asyncio.sleep(.025)
            await sender.locator("#deadZone").fill("20")
            await sender.locator("#stick").scroll_into_view_if_needed()
            stick = await sender.locator("#stick").bounding_box()
            x = stick["x"] + stick["width"] / 2
            y = stick["y"] + stick["height"] / 2
            await sender.mouse.move(x + stick["width"] * .03, y)
            await sender.mouse.down()
            await asyncio.sleep(.15)
            assert gamepad.apply.call_args.args == (0, 0, 0)
            await sender.mouse.move(x + stick["width"] * .45, y)
            async with asyncio.timeout(3):
                while gamepad.apply.call_args.args[1] < 125:
                    await asyncio.sleep(.025)
            await sender.mouse.up()
            async with asyncio.timeout(3):
                while gamepad.apply.call_args.args != (0, 0, 0):
                    await asyncio.sleep(.025)
            await desktop.click("#deny")
            await expect(sender.locator("#controller")).to_be_hidden()
            await expect(desktop.locator("#pair")).to_be_visible()
            gamepad.close.assert_called_once()
            await check_screen(desktop, sender)
            await sender.fill("#code", await desktop.inner_text("#code"))
            await sender.check("#camera")
            await sender.select_option("#quality", "hd")
            await sender.tap("#start")
            await expect(desktop.locator("#preview")).to_have_js_property("naturalWidth", 1280)
            await expect(desktop.locator("#preview")).to_have_js_property("naturalHeight", 720)
            await sender.tap("#stop")
            await expect(desktop.locator("#pair")).to_be_visible()
            await sender.fill("#code", await desktop.inner_text("#code"))
            await sender.select_option("#quality", "low")
            await sender.tap("#start")
            await expect(sender.locator("#status")).to_have_text("Sharing with your computer")
            # Simulate a stalled connection without waiting for a TCP timeout.
            await sender.evaluate("""() => {
              window.captured = document.querySelector('#preview').srcObject.getTracks();
              const send = WebSocket.prototype.send;
              WebSocket.prototype.send = function(data) {
                if (data !== "ping") send.call(this, data);
              };
            }""")
            await expect(sender.locator("#status")).to_contain_text("Connection lost", timeout=22000)
            assert await sender.evaluate("captured.every(t => t.readyState === 'ended')")
            await expect(desktop.locator("#pair")).to_be_visible()
            await check_webkit(pw, desktop, phone)
            await browser.close()
    finally:
        audio.cleanup()
        for runner in runners:
            await runner.cleanup()


async def check_screen(desktop, sender):
    # Only generated content. Never open the runner's actual screen picker.
    await desktop.evaluate("""() => {
      navigator.mediaDevices.getDisplayMedia = async () => {
        const canvas = document.createElement('canvas');
        canvas.width = 320;
        canvas.height = 240;
        const ctx = canvas.getContext('2d');
        window.paintTimer = setInterval(() => {
          ctx.fillStyle = '#27a785';
          ctx.fillRect(0, 0, 320, 240);
          ctx.fillStyle = '#eeeeee';
          ctx.fillRect(Date.now() % 300, 40, 8, 16);
        }, 50);
        const stream = canvas.captureStream(15);
        window.audioTest = new AudioContext();
        const sink = audioTest.createMediaStreamDestination();
        const tone = audioTest.createOscillator();
        tone.connect(sink);
        tone.start();
        stream.addTrack(sink.stream.getAudioTracks()[0]);
        window.testTracks = stream.getTracks();
        return stream;
      };
    }""")
    for mode in ["both", "audio"]:
        await sender.fill("#code", await desktop.inner_text("#code"))
        await sender.check("#display")
        await sender.tap("#start")
        await expect(desktop.locator("#chooseDisplay")).to_be_visible()
        await expect(sender.locator("#watch")).to_be_hidden()
        await desktop.select_option("#displayMode", mode)
        await desktop.click("#chooseDisplay")
        await expect(sender.locator("#sound")).to_be_visible(timeout=15000)
        await expect(sender.locator("#remote")).to_have_js_property("muted", True)
        if mode == "both":
            await expect(sender.locator("#remote")).to_have_js_property("videoWidth", 320, timeout=15000)
        else:
            await expect(sender.locator("#remote")).to_be_hidden()
            assert await desktop.evaluate("testTracks.find(t => t.kind === 'video').readyState === 'ended'")
            assert await sender.evaluate("document.querySelector('#remote').srcObject.getVideoTracks().length === 0")
        await expect(sender.locator("#volumePanel")).to_be_visible()
        await sender.locator("#volume").fill("35")
        await expect(sender.locator("#remote")).to_have_js_property("volume", .35)
        await expect(sender.locator("#remote")).to_have_js_property("muted", True)
        await sender.tap("#sound")
        await expect(sender.locator("#remote")).to_have_js_property("muted", False)
        await sender.tap("#stop")
        await expect(desktop.locator("#pair")).to_be_visible()
        assert await desktop.evaluate("testTracks.every(t => t.readyState === 'ended')")
        await desktop.evaluate("clearInterval(paintTimer)")
        await desktop.evaluate("audioTest.close()")


async def check_webkit(pw, desktop, phone):
    """Mobile layout in Linux WebKit. Generated media replaces native sensors."""
    browser = await pw.webkit.launch()
    try:
        page = await browser.new_page(ignore_https_errors=True, is_mobile=True,
                                      has_touch=True, viewport={"width": 375, "height": 667})
        page.on("pageerror", lambda err: print(err))
        page.on("console", lambda msg: print(msg.text) if msg.type == "error" else None)
        await page.goto(phone)
        await page.fill("#code", await desktop.inner_text("#code"))
        await page.evaluate("""() => {
          navigator.mediaDevices.getUserMedia = async () => {
            throw new DOMException('Permission denied', 'NotAllowedError');
          };
        }""")
        await page.tap("#start")
        await expect(page.locator("#status")).to_contain_text("Capture failed")
        await expect(desktop.locator("#pair")).to_be_visible()
        await page.fill("#code", await desktop.inner_text("#code"))
        await page.evaluate("""() => {
          navigator.mediaDevices.getUserMedia = async constraints => {
            if (constraints.audio || !constraints.video) throw Error("Unexpected permissions");
            const canvas = document.createElement("canvas");
            canvas.width = 320;
            canvas.height = 240;
            const ctx = canvas.getContext("2d");
            window.paint = setInterval(() => {
              ctx.fillStyle = "green";
              ctx.fillRect(0, 0, 320, 240);
            }, 50);
            window.generated = canvas.captureStream(15);
            return generated;
          };
        }""")
        await page.tap("#start")
        await expect(page.locator("#status")).to_have_text("Sharing with your computer")
        await expect(desktop.locator("#preview")).to_have_js_property("naturalWidth", 640)
        await expect(page.locator("#stop")).to_be_in_viewport()
        await page.tap("#stop")
        await expect(desktop.locator("#pair")).to_be_visible()
        assert await page.evaluate("generated.getVideoTracks()[0].readyState === 'ended'")
        await page.evaluate("clearInterval(paint)")
    finally:
        await browser.close()


if __name__ == "__main__":
    asyncio.run(run())
