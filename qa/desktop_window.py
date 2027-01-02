"""Installed GTK test in a disposable X server and isolated USB network."""
import asyncio
import io
import math
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import threading
import time
from unittest.mock import patch

import aiohttp
from PIL import Image

sys.path.insert(0, "/usr/lib/pocketbridge/ui")
from panel import Window, Gtk, GLib, Gio, Gdk, Receiver, ROOT, STARTUP


def spin(until, seconds=12):
    start = time.monotonic()
    while time.monotonic() - start < seconds:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if until():
            return
        time.sleep(.015)
    raise AssertionError("Unexpected desktop state or timeout")


def wait(seconds):
    start = time.monotonic()
    spin(lambda: time.monotonic() > start + seconds, seconds + 2)


def capture(window, name):
    wait(.25)
    surface = window.get_window()
    w, h = window.get_size()
    picture = Gdk.pixbuf_get_from_window(surface, 0, 0, w, h)
    picture.savev(name + ".png", "png", [], [])
    # Keep a small, credential-free visual diagnostic in the CI log.
    # Only synthetic live video or an offline screen can be rendered here.
    assert window.phase in ("live", "waiting") and not window.code.get_text()
    import base64
    ok, data = picture.scale_simple(735, 495, 2).save_to_bufferv("jpeg", ["quality"], ["83"])
    if ok:
        encoded = base64.b64encode(data).decode()
        for offset in range(0, len(encoded), 4000):
            print(f"preview-{name} " + encoded[offset:offset+4000])
    print(name, w, h, "minimum size", window.get_child().get_child().get_child().get_preferred_size()[0].width,
          flush=True)


def respond(response):
    for dialog in Gtk.Window.list_toplevels():
        if isinstance(dialog, Gtk.Dialog) and dialog.get_visible():
            dialog.response(response)
            return False
    return True


async def phone(event, output=False, keyboard=None, radios=False, parcel=False, switch=None):
    url = event["address"]
    # The test peer verifies the certificate pin from the actual on-screen QR.
    import base64
    pairing = subprocess.check_output(["zbarimg", "--quiet", "--raw", "-"],
                                      input=base64.b64decode(event["qr"])).decode().strip()
    version, token, pairing = pairing.splitlines()
    assert version == "PBSCAN1" and len(token) == 32
    assert pairing.startswith(url + "/#pbt1=")
    cert = bytes.fromhex(pairing.split("#pbt1=")[1])
    frame = io.BytesIO()
    Image.new("RGB", (1280, 720), (42, 137, 132)).save(frame, "JPEG")
    tone = b"".join(struct.pack("<h", int(9000 * math.sin(i * math.tau / 96))) for i in range(960))
    async with aiohttp.ClientSession() as client:
        async with client.ws_connect(url + "/ws", origin=url, ssl=aiohttp.Fingerprint(cert)) as ws:
            await ws.send_str("scan:" + token)
            reply = await ws.receive_str(timeout=5)
            assert reply.startswith("compare:")
            event["number"] = reply[8:]
            assert await ws.receive_str() == "ready"
            if parcel:
                import hashlib
                await ws.send_str("parcel:open")
                assert await ws.receive_str() == "parcel:ready"
                await ws.send_str('parcel:offer:{"name":"Text","kind":"text","size":5}')
                assert await ws.receive_str(timeout=5) == "parcel:next"
                await ws.send_bytes(b"\x0dhello")
                assert await ws.receive_str() == "parcel:next"
                await ws.send_str("parcel:digest:" + hashlib.sha256(b"hello").hexdigest())
                assert await ws.receive_str() == "parcel:done"
                async for _ in ws:
                    pass
                return
            if radios:
                await ws.send_str("radios:start")
                await ws.send_str("radios:hotspot:on")
                assert await ws.receive_str(timeout=5) == "radios:scan"
                for reply in ("scanning", "device:0123456789abcdef:Desk sensor", "done"):
                    await ws.send_str("radios:" + reply)
                assert await ws.receive_str(timeout=5) == "radios:read:0123456789abcdef"
                await ws.send_str("radios:reading")
                await ws.send_str("radios:battery:62")
                async for _ in ws:
                    pass
                return
            if keyboard is not None:
                await ws.send_str("remote:request")
                assert await ws.receive_str(timeout=12) == "remote:on"
                await ws.send_str("input:check")
                assert await ws.receive_str(timeout=4) == "input:active"
                assert await asyncio.to_thread(keyboard.wait, 10)
                for packet in (b"\x0b\x00Desk 2!", bytes([11,2]), bytes([11,5]), b"\x0b\x00#"):
                    await ws.send_bytes(packet)
                    assert await ws.receive_str(timeout=4) == "keys:sent"
                await ws.send_bytes(bytes([4,0,24,12]))
                assert await asyncio.to_thread(switch.wait, 10)
                await ws.send_str("session:idle")
                assert await ws.receive_str(timeout=5) == "session:idle"
                await ws.send_str("start")
                await ws.send_str("tablet:request")
                await ws.send_str("input:check")
                assert await ws.receive_str(timeout=4) == "input:pending"
                assert await ws.receive_str(timeout=10) == "input:declined"
                await ws.send_str("session:idle")
                assert await ws.receive_str(timeout=5) == "session:idle"
                await ws.send_str("start")
                await ws.send_str("remote:request")
                assert await ws.receive_str(timeout=5) == "remote:on"
                async for _ in ws:
                    pass
                return
            if output:
                await ws.send_str("speaker:request")
                assert await ws.receive_str(timeout=10) == "speaker:on"
                async for _ in ws:
                    pass
                return
            await ws.send_str("call:video,audio")
            await ws.send_bytes(bytes([6, 81, 1]))
            await ws.send_bytes(b'\x0a["light",123,240]')
            await ws.send_bytes(b'\x05[12.345,1.123,1000]')
            async def media():
                start = time.monotonic()
                for i in range(1800):
                    await asyncio.sleep(max(0, start + i/150 - time.monotonic()))
                    if i % 5 == 0:
                        await ws.send_bytes(b"\x01" + frame.getvalue())
                    if i % 3 == 0:
                        await ws.send_bytes(b"\x02" + tone)
            task = asyncio.create_task(media())
            try:
                async for _ in ws:
                    pass
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


def test():
    receiver = Receiver([str(ROOT / "PocketBridge")], ("--tether-interface", "tether0"))
    app = Gtk.Application(application_id="ai.hassanraza.PocketBridgeTest")
    app.register(None)
    win = Window(app, receiver)
    latest = {}
    original = win.render
    def record(event):
        latest.clear()
        latest.update(event)
        original(event)
    win.render = record
    def approve_scan():
        spin(lambda: latest.get("compare") and event.get("number") and win.accept_pair.get_visible())
        assert latest["compare"] == win.code.get_text() == event["number"]
        assert win.qr.get_pixbuf() is None
        win.accept_pair.clicked()
    try:
        spin(lambda: win.phase == "pair" and win.qr.get_pixbuf() is not None)
        assert not win.code.get_text()
        win.switch_pair.clicked()
        spin(lambda: bool(latest.get("code")))
        assert len(win.code.get_text().split()) == 4
        win.switch_pair.clicked()
        spin(lambda: latest.get("qr") and not latest.get("code"))
        assert win.install.get_sensitive()
        assert not win.stop.get_visible()
        assert win.devices[0] and not win.devices[2], win.devices[:3]
        with socket.socket() as probe:
            assert probe.connect_ex(("127.0.0.1", 8765)) != 0
        win.autostart.set_active(True)
        assert STARTUP.exists()
        win.autostart.set_active(False)
        assert not STARTUP.exists()
        with patch("panel.setup") as setup:
            GLib.timeout_add(100, respond, Gtk.ResponseType.CANCEL)
            win.install.clicked()
            setup.assert_not_called()
            assert "cancelled" in win.notice.get_text()
            setup.return_value = 126
            GLib.timeout_add(100, respond, Gtk.ResponseType.OK)
            win.install.clicked()
            spin(lambda: not win.busy and win.phase == "pair")
            setup.assert_called_once_with("install-boot")
            assert "cancelled" in win.notice.get_text()
        win.retry.clicked()
        spin(lambda: win.phase == "pair" and not win.busy)
        event = latest.copy()
        print("Setup cancellation, authorization denial, login toggle and retry passed", flush=True)
        errors = []
        def simulate():
            try:
                asyncio.run(phone(event))
            except Exception as exc:
                errors.append(type(exc).__name__)
        peer = threading.Thread(target=simulate, daemon=True)
        peer.start()
        approve_scan()
        spin(lambda: bool(errors) or (win.phase == "live" and win.rates.camera and win.rates.mic
                                     and win.preview.get_pixbuf() and win.meter.get_fraction() > 0))
        assert not errors, errors
        assert not win.code.get_text() and win.qr.get_pixbuf() is None
        labels = win.sensors.get_text()
        assert "81%" in labels and "240.0 lux" in labels and "±1000 m" in labels
        assert "12.345" not in labels
        print("Sensor summary and coordinate redaction passed", flush=True)
        assert win.stop.get_sensitive() and not win.install.get_sensitive()
        spin(lambda: win.rates.camera >= 28 and win.rates.mic >= 47)
        spin(lambda: win.call_button.get_visible() and "Linux is receiving" in win.health.get_text())
        with patch("panel.subprocess.Popen") as start, patch("panel.os.killpg") as stop:
            start.return_value.poll.return_value = None
            win.call_button.clicked()
            assert win.check is not None
            win.call_button.clicked()
            assert win.check is None and stop.called
        win.message("")
        print("Live call diagnostics and cancellation passed", flush=True)
        capture(win, "live")
        print("Verified QR, private channel, camera and audio", win.camera.get_text(), win.audio.get_text(), flush=True)
        win.stop.clicked()
        spin(lambda: win.phase == "pair" and not peer.is_alive())
        assert not win.sensors.get_visible() and not win.sensors.get_text()
        assert win.meter.get_fraction() == 0 and win.preview.get_pixbuf() is None
        assert event["qr"] != latest["qr"]
        assert b"pocketbridge_" not in subprocess.check_output(["pactl", "list", "short", "sources"])
        # Route approval through the real private desktop connection.
        guard = subprocess.check_output(["pactl", "load-module", "module-null-sink",
                                         "sink_name=desktop_guard"], text=True).strip()
        subprocess.check_call(["pactl", "set-default-sink", "desktop_guard"])
        event = latest.copy()
        def play():
            try:
                asyncio.run(phone(event, True))
            except Exception as exc:
                errors.append(type(exc).__name__)
        playback = threading.Thread(target=play, daemon=True)
        playback.start()
        approve_scan()
        spin(lambda: win.grant.get_visible())
        assert b"pb_phone_" not in subprocess.check_output(["pactl", "list", "short", "sinks"])
        win.grant.clicked()
        spin(lambda: latest.get("speaker") == "active" or errors)
        assert not errors, errors
        assert b"pb_phone_" in subprocess.check_output(["pactl", "list", "short", "sinks"])
        win.stop.clicked()
        spin(lambda: win.phase == "pair" and not playback.is_alive())
        assert not errors and b"pb_phone_" not in subprocess.check_output(["pactl", "list", "short", "sinks"])
        subprocess.check_call(["pactl", "unload-module", guard])
        print("Native speaker approval and removal passed", flush=True)
        event = latest.copy()
        def parcel_peer():
            try:
                asyncio.run(phone(event, parcel=True))
            except Exception as exc:
                errors.append(type(exc).__name__)
        offer = threading.Thread(target=parcel_peer, daemon=True)
        offer.start()
        approve_scan()
        spin(lambda: win.stack.get_visible_child_name() == "parcel" and win.receive.get_visible())
        assert "hello" not in win.transfer_label.get_text() and not win.copy_received.get_visible()
        win.receive.clicked()
        spin(lambda: win.copy_received.get_visible())
        assert win.offer["text"] == "hello"
        GLib.timeout_add(100, respond, Gtk.ResponseType.CANCEL)
        win.copy_received.clicked()
        win.stop.clicked()
        spin(lambda: win.phase == "pair" and not offer.is_alive())
        assert not errors and win.offer is None and not win.transfer_label.get_text()
        print("Native transfer preview, copy cancellation and cleanup passed", flush=True)
        event = latest.copy()
        def radio_peer():
            try:
                asyncio.run(phone(event, radios=True))
            except Exception as exc:
                errors.append(type(exc).__name__)
        accessory = threading.Thread(target=radio_peer, daemon=True)
        accessory.start()
        approve_scan()
        spin(lambda: win.hotspot.get_text().endswith("on"))
        assert win.stack.get_visible_child_name() == "radios" and not win.radio_read.get_sensitive()
        win.radio_scan.clicked()
        spin(lambda: win.radio_read.get_sensitive())
        assert "Desk sensor" in win.radio_list.get_active_text()
        win.radio_read.clicked()
        spin(lambda: "62%" in win.radio_hint.get_text())
        win.stop.clicked()
        spin(lambda: win.phase == "pair" and not accessory.is_alive())
        assert not errors and win.radio_list.get_active_id() is None and not win.hotspot.get_text()
        print("Simulated Bluetooth discovery, battery, hotspot status and cleanup passed", flush=True)
        event = latest.copy()
        ready_to_type = threading.Event()
        switch = threading.Event()
        def keyboard_peer():
            try:
                asyncio.run(phone(event, keyboard=ready_to_type, switch=switch))
            except Exception as exc:
                errors.append(type(exc).__name__)
        typing = threading.Thread(target=keyboard_peer, daemon=True)
        typing.start()
        approve_scan()
        spin(lambda: win.allow_input.get_visible() or errors)
        assert not errors, errors
        assert win.allow_input.get_label() == "Allow mouse and keyboard"
        assert win.decline_input.get_visible() and win.allow_input.get_sensitive()
        win.allow_input.clicked()
        assert not win.allow_input.get_sensitive()
        spin(lambda: latest.get("permission") == "active" or errors)
        assert not errors, errors
        test_window = Gtk.Window()
        field = Gtk.Entry()
        test_window.add(field)
        test_window.show_all()
        test_window.present()
        field.grab_focus()
        spin(lambda: field.has_focus())
        pointer = Gdk.Display.get_default().get_default_seat().get_pointer()
        _, x, y = pointer.get_position()
        ready_to_type.set()
        spin(lambda: field.get_text() == "Desk #2" or errors)
        assert not errors, errors
        spin(lambda: pointer.get_position()[1:] != (x, y))
        test_window.destroy()
        assert win.close_window() and not win.closing
        win.present()
        switch.set()
        spin(lambda: latest.get("input") == "tablet" or errors)
        assert not errors and win.allow_input.get_sensitive() and win.allow_input.get_visible(), errors
        assert win.allow_input.get_label() == "Allow drawing tablet"
        win.decline_input.clicked()
        spin(lambda: latest.get("input") == "remote" and latest.get("reused") and latest.get("permission") == "active")
        print("Close kept session alive, tablet action enabled, keyboard grant reused", flush=True)
        win.stop.clicked()
        spin(lambda: win.phase == "pair" and not typing.is_alive())
        assert not errors and not win.allow_input.get_visible(), errors
        print("Approved pointer and keyboard typed into a separate GTK app, edited and stopped", flush=True)
        event = latest.copy()
        peer = threading.Thread(target=simulate, daemon=True)
        peer.start()
        approve_scan()
        spin(lambda: win.phase == "live" and win.preview.get_pixbuf() is not None)
        # The disposable dbus-run-session has no screensaver. Simulate the
        # documented signal without invoking any lock or sleep method.
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        owner = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                              "org.freedesktop.DBus", "RequestName",
                              GLib.Variant("(su)", ("org.freedesktop.ScreenSaver", 4)),
                              None, Gio.DBusCallFlags.NONE, 3000, None)
        assert owner.unpack()[0] == 1
        def screen(active):
            bus.emit_signal(None, "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver",
                            "ActiveChanged", GLib.Variant("(b)", (active,)))
        screen(True)
        spin(lambda: win.paused and not win.busy and receiver.child is None and not peer.is_alive())
        assert not win.code.get_text() and win.preview.get_pixbuf() is None
        assert not win.sensors.get_visible() and not win.meter.get_fraction()
        assert b"pocketbridge_" not in subprocess.check_output(["pactl", "list", "short", "sources"])
        screen(False)
        wait(.3)
        assert win.paused and receiver.child is None and not errors, errors
        win.retry.clicked()
        spin(lambda: not win.paused and win.phase == "pair" and not win.busy)
        assert event["qr"] != latest["qr"]
        win.session_event(None, None, None, None, "PrepareForSleep", GLib.Variant("(b)", (True,)), None)
        spin(lambda: win.paused and receiver.child is None and not win.busy)
        print("Simulated lock and sleep cleared sharing, explicit restart rotated pairing", flush=True)
        win.quit()
        spin(lambda: receiver.child is None)
        print("Stop, pairing rotation, source cleanup and exit passed", flush=True)
    finally:
        receiver.shutdown()
        win.destroy()
    # Automatic detection ignores this dummy interface until explicitly selected.
    idle = Receiver([str(ROOT / "PocketBridge")])
    second = Window(app, idle)
    try:
        spin(lambda: second.ready and second.phase == "waiting")
        capture(second, "waiting")
        GLib.timeout_add(50, respond, Gtk.ResponseType.CANCEL)
        second.network.clicked()
        assert second.local_link is None and idle.transport == ("--tether",)
        GLib.timeout_add(50, respond, Gtk.ResponseType.OK)
        second.network.clicked()
        spin(lambda: second.phase == "pair" and second.last_qr and not second.busy)
        assert second.local_link.name == "tether0" and not second.switch_pair.get_visible()
        assert second.status.get_text() == "Local network"
        second.network.clicked()
        spin(lambda: second.ready and second.phase == "waiting" and not second.busy)
        assert idle.transport == ("--tether",) and not second.local_link
        print("Installed trusted LAN selector, cancellation, one-scan mode and USB return passed", flush=True)
    finally:
        idle.shutdown()
        second.destroy()


if __name__ == "__main__":
    test()
