import asyncio
import io
import json
import unittest
from unittest.mock import AsyncMock, Mock, patch

from aiohttp import WSMsgType, WSServerHandshakeError
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

from bridge import Session, app, decode, pairing_url
from outputs import Outputs

PHONE = "https://192.168.1.10:8443"
LOCAL = "http://127.0.0.1:8765"


def headers(origin):
    return {"Host": origin.split("//")[1], "Origin": origin}


def frame(size=(640, 480)):
    buf = io.BytesIO()
    Image.new("RGB", size, "green").save(buf, "JPEG")
    return b"\x01" + buf.getvalue()


class Validation(unittest.TestCase):
    def test_pairing_url(self):
        pem = "-----BEGIN CERTIFICATE-----\nYWJj\n-----END CERTIFICATE-----\n"
        self.assertEqual(pairing_url(PHONE, pem + pem.replace("YWJj", "YWJk")),
                         PHONE + "/#pb1=ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_bad_packets(self):
        for data in [b"", b"\x01bad", frame((32, 32)), b"\x02short",
                     b"\x03[0,1,2,3,4,5,NaN]", b"\x03[0,true,2,3,4,5,6]",
                     b"\x03{}", b"\x04"]:
            with self.subTest(packet=data[:10]), self.assertRaises((ValueError, OSError)):
                decode(data)


class Stream(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.out = AsyncMock()
        self.session = Session(self.out, PHONE)
        self.clients = {}
        for origin in (PHONE, LOCAL):
            client = TestClient(TestServer(app(self.session, origin, origin == PHONE)))
            self.addAsyncCleanup(client.close)
            await client.start_server()
            self.clients[origin] = client

    async def connect(self, origin, code=None):
        ws = await self.clients[origin].ws_connect("/ws", headers=headers(origin))
        if code is not None:
            await ws.send_str(code)
        return ws

    async def test_pages_separated(self):
        for origin, expected, forbidden in [(PHONE, "phone", "desktop"), (LOCAL, "desktop", "phone")]:
            client = self.clients[origin]
            page = await client.get("/", headers=headers(origin))
            self.assertIn(expected + ".js", await page.text())
            self.assertNotIn(self.session.code, await page.text())
            other = await client.get("/" + forbidden + ".js", headers=headers(origin))
            self.assertEqual(other.status, 404)

    async def test_host_and_origin(self):
        for bad in [{"Host": "example.org"}, {"Origin": "https://example.org"}]:
            with self.assertRaises(WSServerHandshakeError) as error:
                await self.clients[LOCAL].ws_connect("/ws", headers=headers(LOCAL) | bad)
            self.assertEqual(error.exception.status, 403)

    async def test_pairing(self):
        code = self.session.code
        for value in ["no", "ø", code]:
            if value == code:
                self.session.expires = 0
            ws = await self.connect(PHONE, value)
            self.assertEqual((await ws.receive(timeout=2)).data, 1008)
        self.assertIsNone(self.session.sender)

    async def test_media_and_stop(self):
        viewer = await self.connect(LOCAL)
        code = (await viewer.receive_json(timeout=2))["code"]
        phone = await self.connect(PHONE, code)
        self.assertEqual(await phone.receive_str(timeout=2), "ready")
        self.assertIsNone((await viewer.receive_json(timeout=2))["code"])
        second = await self.connect(PHONE, code)
        self.assertEqual((await second.receive(timeout=2)).data, 1008)
        await phone.send_str("ping")
        self.assertEqual(await phone.receive_str(timeout=2), "pong")
        packet = frame()
        await phone.send_bytes(packet)
        self.assertEqual(await viewer.receive_bytes(timeout=2), packet[1:])
        self.out.video.assert_awaited_once()
        pcm = b"\x00\x40" * 960
        await phone.send_bytes(b"\x02" + pcm)
        self.assertEqual(await viewer.receive_json(timeout=2), {"peak": 0.5})
        self.out.audio.assert_awaited_once_with(pcm)
        motion = [100, 0, 0, 9.81, None, None, None]
        await phone.send_bytes(b"\x03" + json.dumps(motion).encode())
        self.assertEqual(await viewer.receive_json(timeout=2), {"motion": motion})
        await viewer.send_str("stop")
        self.assertEqual((await phone.receive(timeout=2)).type, WSMsgType.CLOSE)
        self.assertNotEqual((await viewer.receive_json(timeout=2))["code"], code)
        self.out.stop.assert_awaited_once()
        replay = await self.connect(PHONE, code)
        self.assertEqual((await replay.receive(timeout=2)).data, 1008)

    async def test_disconnect_and_repair(self):
        first = await self.connect(PHONE, self.session.code)
        await first.receive_str(timeout=2)
        await first.close()
        async with asyncio.timeout(2):
            while self.session.sender is not None:
                await asyncio.sleep(.01)
        second = await self.connect(PHONE, self.session.code)
        self.assertEqual(await second.receive_str(timeout=2), "ready")
        await second.send_bytes(b"bad")
        self.assertEqual((await second.receive(timeout=2)).data, 1007)

    async def test_audio_cleanup(self):
        with patch("outputs.pulse", side_effect=["42", OSError(), ""]) as pulse:
            outputs = Outputs()
            outputs.use_mic = True
            await outputs.audio(bytes(1920))
            pulse.assert_called_with("unload-module", "42")
            self.assertFalse(outputs.use_mic)

    async def test_stereo_cable(self):
        driver = Mock()
        driver.query_devices.return_value = {"name": "Test loopback"}
        with patch.dict("sys.modules", sounddevice=driver):
            outputs = Outputs(cable=0)
            with self.assertRaises(ValueError):
                Outputs(cable=-1)
        await outputs.audio(b"\x01\x02\xfe\xff" * 480)
        stream = driver.RawOutputStream.return_value
        stream.write.assert_called_once_with(b"\x01\x02\x01\x02\xfe\xff\xfe\xff" * 480)
        await outputs.stop()
        stream.close.assert_called_once()
        driver.query_devices.return_value = {"name": "Other device"}
        await outputs.audio(bytes(1920))
        self.assertFalse(outputs.use_mic)
        driver.RawOutputStream.assert_called_once()

    async def test_motion_access(self):
        path = "/api/v1/motion"
        token = "a" * 64
        for origin, enabled, extra, status in [
            (PHONE, True, {}, 404), (LOCAL, False, {}, 404),
            (LOCAL, True, {}, 403), (LOCAL, True, {"Authorization": "Bearer bad"}, 403),
            (LOCAL, True, {"Authorization": "Bearer " + token, "Origin": LOCAL}, 403),
            (LOCAL, True, {"Authorization": "Bearer " + token}, 409),
        ]:
            self.session.motion_token = token if enabled else None
            with self.assertRaises(WSServerHandshakeError) as err:
                await self.clients[origin].ws_connect(path, headers={"Host": headers(origin)["Host"], **extra})
            self.assertEqual(err.exception.status, status)

    async def test_location_isolated_and_revoked(self):
        phone = await self.connect(PHONE, self.session.code)
        self.assertEqual(await phone.receive_str(timeout=2), "ready")
        local = self.clients[LOCAL]
        path = "/api/v1/location"
        self.session.motion_token = "a" * 64
        auth = {"Host": headers(LOCAL)["Host"], "Authorization": "Bearer " + "b" * 64}
        self.assertEqual((await local.get(path, headers=auth)).status, 404)
        self.session.location_token = "b" * 64
        wrong = dict(auth, Authorization="Bearer " + self.session.motion_token)
        for bad in (wrong, dict(auth, Origin=LOCAL)):
            self.assertEqual((await local.get(path, headers=bad)).status, 403)
        gps = await local.ws_connect(path, headers=auth)
        imu = await local.ws_connect("/api/v1/motion", headers=wrong)
        await phone.send_bytes(b'\x0a["light",0,3.75]')
        await phone.send_bytes(b"\x03[50,0,0,9.81,null,null,null]")
        await phone.send_bytes(b"\x05[10,20,1000]")
        self.assertEqual(await gps.receive_json(timeout=2), {"location": [10,20,1000]})
        self.assertEqual((await imu.receive_json(timeout=2))["motion"][0], 50)
        await phone.send_bytes(b'\x0a["location",100,null]')
        self.assertEqual((await gps.receive(timeout=2)).type, WSMsgType.CLOSE)
        self.assertEqual((await local.get(path, headers=auth)).status, 409)
        await phone.send_bytes(b"\x05[1,2,50]")
        await phone.send_bytes(b"\x03[250,0,1,0,null,null,null]")
        self.assertEqual((await imu.receive_json(timeout=2))["motion"][0], 250)
        self.assertNotIn("location", self.session.readings.last)
        await phone.close()
        self.assertEqual((await imu.receive(timeout=2)).type, WSMsgType.CLOSE)
        self.assertFalse(self.session.readings.last)

    async def test_motion_isolation(self):
        self.session.motion_token = "a" * 64
        phone = await self.connect(PHONE, self.session.code)
        self.assertEqual(await phone.receive_str(timeout=2), "ready")
        feed = await self.clients[LOCAL].ws_connect("/api/v1/motion", headers={
            "Host": headers(LOCAL)["Host"], "Authorization": "Bearer " + self.session.motion_token})
        await phone.send_bytes(frame())
        await phone.send_bytes(b"\x02" + bytes(1920))
        await phone.send_bytes(b"\x05[20,45,5]")
        await phone.send_bytes(bytes([6, 82, 0]))
        await phone.send_bytes(b"\x03[77,1,2,3,null,5,6]")
        self.assertEqual(await feed.receive_json(timeout=2), {"motion": [77, 1, 2, 3, None, 5, 6]})
        await phone.close()
        self.assertEqual((await feed.receive(timeout=2)).type, WSMsgType.CLOSE)

    async def test_address_qr(self):
        for origin in [LOCAL, PHONE]:
            with patch.dict("sys.modules", qrcode=Mock()) as modules:
                qr = modules["qrcode"]
                qr.make.return_value.save.side_effect = lambda target, format: target.write(b"PNG")
                response = await self.clients[origin].get("/address.png", headers=headers(origin))
                if origin == PHONE:
                    self.assertEqual(response.status, 404)
                    qr.make.assert_not_called()
                else:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.content_type, "image/png")
                    self.assertEqual(await response.read(), b"PNG")
                    self.assertEqual(qr.make.call_args.args, (PHONE,))

    async def test_touchpad_off_by_default(self):
        phone = await self.connect(PHONE, self.session.code)
        await phone.receive_str(timeout=2)
        await phone.send_str("touch:request")
        self.assertEqual(await phone.receive_str(timeout=2), "touch:off")
        await phone.send_bytes(bytes([4, 2, 0, 0]))
        self.assertEqual((await phone.receive(timeout=2)).data, 1008)

    async def request_pad(self):
        backend = Mock()
        self.session.pad.factory = Mock(return_value=backend)
        viewer = await self.connect(LOCAL)
        code = (await viewer.receive_json(timeout=2))["code"]
        phone = await self.connect(PHONE, code)
        await phone.receive_str(timeout=2)
        await viewer.receive_json(timeout=2)
        await phone.send_str("touch:request")
        request = (await viewer.receive_json(timeout=2))["touch"]
        self.assertTrue(request)
        return backend, viewer, phone, request

    async def test_grant_revoke_and_late_packets(self):
        backend, viewer, phone, request = await self.request_pad()
        await viewer.send_str("touch:allow:incorrect")
        await phone.send_bytes(bytes([4, 2, 0, 0]))
        await phone.send_str("ping")
        self.assertEqual(await phone.receive_str(timeout=2), "pong")
        self.session.pad.factory.assert_not_called()
        await viewer.send_str("touch:allow:" + request)
        self.assertEqual(await phone.receive_str(timeout=2), "touch:on")
        await phone.send_bytes(bytes([4, 0, 250, 9]))
        await phone.send_str("ping")
        self.assertEqual(await phone.receive_str(timeout=2), "pong")
        backend.apply.assert_called_once_with(0, -6, 9)
        await viewer.send_str("touch:deny")
        self.assertEqual(await phone.receive_str(timeout=2), "touch:off")
        backend.close.assert_called_once()
        await viewer.send_str("touch:allow:" + request)
        await phone.send_bytes(bytes([4, 0, 1, 1]))
        await phone.send_str("ping")
        self.assertEqual(await phone.receive_str(timeout=2), "pong")
        backend.apply.assert_called_once()

    async def test_dashboard_owns_grant(self):
        backend, viewer, phone, request = await self.request_pad()
        await viewer.send_str("touch:allow:" + request)
        self.assertEqual(await phone.receive_str(timeout=2), "touch:on")
        await viewer.close()
        self.assertEqual(await phone.receive_str(timeout=2), "touch:off")
        backend.close.assert_called_once()
        self.assertIsNone(self.session.pad.owner)

    async def test_cross_session_approval_rejected(self):
        backend, viewer, phone, request = await self.request_pad()
        await phone.close()
        code = (await viewer.receive_json(timeout=2))["code"]
        next_phone = await self.connect(PHONE, code)
        await next_phone.receive_str(timeout=2)
        await viewer.receive_json(timeout=2)
        await next_phone.send_str("touch:request")
        new_request = (await viewer.receive_json(timeout=2))["touch"]
        self.assertNotEqual(request, new_request)
        await viewer.send_str("touch:allow:" + request)
        await viewer.send_str("touch:deny")
        self.assertEqual(await next_phone.receive_str(timeout=2), "touch:off")
        self.session.pad.factory.assert_not_called()

    async def test_malformed_pointer_input(self):
        backend, viewer, phone, request = await self.request_pad()
        await viewer.send_str("touch:allow:" + request)
        await phone.receive_str(timeout=2)
        await phone.send_bytes(bytes([4, 0, 90, 0]))
        self.assertEqual((await phone.receive(timeout=2)).data, 1007)
        backend.apply.assert_not_called()

    async def test_optional_readings(self):
        viewer = await self.connect(LOCAL)
        code = (await viewer.receive_json(timeout=2))["code"]
        phone = await self.connect(PHONE, code)
        await phone.receive_str(timeout=2)
        await viewer.receive_json(timeout=2)
        await phone.send_bytes(b"\x05[12.5,-170.1,30]")
        await phone.send_bytes(bytes([6, 75, 1]))
        self.assertEqual(await viewer.receive_json(timeout=2), {"location": [12.5, -170.1, 30]})
        self.assertEqual(await viewer.receive_json(timeout=2), {"battery": [75, True]})
        await phone.close()
        self.assertIsNotNone((await viewer.receive_json(timeout=2))["code"])
        self.assertNotIn("location", self.session.state())
        self.assertNotIn("battery", self.session.state())

    def test_invalid_readings(self):
        for body in ["[91,0,1]", "[0,-181,10]", "[1,2,-1]", "[null,0,1]", "[0,0,NaN]",
                     "[0,Infinity,1]", "[0,1,true]", "[1,2]", "{}", "[1,2,3,4]"]:
            with self.assertRaises(ValueError):
                decode(b"\x05" + body.encode())
        for body in [[101, 0], [42, 2], [55], [80, 1, 0]]:
            with self.assertRaises(ValueError):
                decode(bytes([6] + body))

    async def test_manual_pairing_payload(self):
        qr = PHONE + "/#pb1=" + "a" * 64
        self.session.qr_url = qr
        viewer = await self.connect(LOCAL)
        idle = await viewer.receive_json(timeout=2)
        self.assertEqual(idle["pairing"], qr)
        self.assertNotIn(idle["code"], idle["pairing"])
        phone = await self.connect(PHONE, idle["code"])
        self.assertEqual(await phone.receive_str(timeout=2), "ready")
        self.assertIsNone((await viewer.receive_json(timeout=2))["pairing"])

    async def file_pair(self):
        self.session.files = True
        viewer = await self.connect(LOCAL)
        code = (await viewer.receive_json(timeout=2))["code"]
        phone = await self.connect(PHONE, code)
        await phone.receive_str(timeout=2)
        await viewer.receive_json(timeout=2)
        await phone.send_str("files:request")
        mobile_key = (await phone.receive_str(timeout=2)).removeprefix("files:")
        local_key = (await viewer.receive_json(timeout=2))["fileToken"]
        self.assertNotEqual(local_key, mobile_key)
        wrong = await self.clients[PHONE].ws_connect("/files", headers=headers(PHONE))
        await wrong.send_str(local_key)
        self.assertEqual((await wrong.receive(timeout=2)).data, 1008)
        send = await self.clients[PHONE].ws_connect("/files", headers=headers(PHONE))
        receive = await self.clients[LOCAL].ws_connect("/files", headers=headers(LOCAL))
        await send.send_str(mobile_key)
        await receive.send_str(local_key)
        for peer in [send, receive]:
            self.assertEqual(await peer.receive_str(timeout=2), "ready")
        return phone, send, receive

    async def test_file_both_directions(self):
        phone, a, b = await self.file_pair()
        await phone.send_str("touch:request")
        self.assertEqual(await phone.receive_str(timeout=2), "touch:off")
        for sender, recipient in [(a, b), (b, a)]:
            offer = {"name": "sample.dat", "size": 65539}
            await sender.send_json(offer)
            self.assertEqual(await recipient.receive_json(timeout=2), offer)
            await recipient.send_str("accept")
            for data in (b"x" * 65536, b"end"):
                self.assertEqual(await sender.receive_str(timeout=2), "next")
                await sender.send_bytes(data)
                self.assertEqual(await recipient.receive_bytes(timeout=2), data)
                await recipient.send_str("received")
            self.assertEqual(await sender.receive_str(timeout=2), "done")
        await phone.close()
        for ws in [a, b]:
            self.assertEqual((await ws.receive(timeout=2)).type, WSMsgType.CLOSE)
        self.assertIsNone(self.session.relay)

    async def test_file_denied(self):
        phone, a, b = await self.file_pair()
        await a.send_json({"name": "file.txt", "size": 1})
        await b.receive_json(timeout=2)
        await b.send_str("decline")
        self.assertEqual(await a.receive_str(timeout=2), "declined")
        await a.send_bytes(b"x")
        self.assertEqual((await a.receive(timeout=2)).data, 1008)
        self.assertEqual((await b.receive(timeout=2)).type, WSMsgType.CLOSE)
        await phone.send_str("ping")
        self.assertEqual(await phone.receive_str(timeout=2), "pong")

    async def test_file_off_by_default(self):
        phone = await self.connect(PHONE, self.session.code)
        await phone.receive_str(timeout=2)
        await phone.send_str("files:request")
        self.assertEqual(await phone.receive_str(timeout=2), "files:off")
        with self.assertRaises(WSServerHandshakeError) as err:
            await self.clients[PHONE].ws_connect("/files", headers=headers(PHONE))
        self.assertEqual(err.exception.status, 404)

    async def test_file_short_chunk(self):
        phone, a, b = await self.file_pair()
        await a.send_json({"name": "file.txt", "size": 5})
        await b.receive_json(timeout=2)
        await b.send_str("accept")
        self.assertEqual(await a.receive_str(timeout=2), "next")
        await a.send_bytes(b"four")
        self.assertEqual((await a.receive(timeout=2)).data, 1008)
        self.assertEqual((await b.receive(timeout=2)).type, WSMsgType.CLOSE)

    def test_file_limits(self):
        from transfer import offer
        for name in ["../file", "dir/file", "C:\\file", ".hidden", "x\u202e.exe", "x\n", "a" * 241]:
            with self.assertRaises(ValueError):
                offer(json.dumps({"name": name, "size": 5}))
        for size in [True, 1.5, 0, -3, 32 * 1024 * 1024 + 1]:
            with self.assertRaises(ValueError):
                offer(json.dumps({"name": "example", "size": size}))

    async def test_display_disabled(self):
        phone = await self.connect(PHONE, self.session.code)
        await phone.receive_str(timeout=2)
        await phone.send_str("display:request")
        self.assertEqual(await phone.receive_str(timeout=2), "display:off")
        self.assertEqual((await phone.receive(timeout=2)).data, 1008)

    async def test_display_handshake(self):
        self.session.display_enabled = True
        desktop = await self.connect(LOCAL)
        phone = await self.connect(PHONE, (await desktop.receive_json(timeout=2))["code"])
        await phone.receive_str(timeout=2)
        await desktop.receive_json(timeout=2)
        await phone.send_str("display:request")
        session_id = (await desktop.receive_json(timeout=2))["display"]
        self.assertTrue(session_id)
        await desktop.send_str("display:offer:old:v=0")
        self.assertEqual(await desktop.receive_json(timeout=2), {"displayError": True})
        offer = "display:offer:" + session_id + ":v=0"
        await desktop.send_str(offer)
        self.assertEqual(await phone.receive_str(timeout=2), "display:offer:v=0")
        await desktop.send_str(offer)
        self.assertEqual(await desktop.receive_json(timeout=2), {"displayError": True})
        await phone.send_str("display:answer:v=0")
        self.assertEqual(await desktop.receive_json(timeout=2), {"answer": "v=0", "displayId": session_id})
        await desktop.close()
        self.assertEqual((await phone.receive(timeout=2)).type, WSMsgType.CLOSE)

    async def test_display_conflicts(self):
        self.session.display_enabled = True
        self.session.files = True
        phone = await self.connect(PHONE, self.session.code)
        await phone.receive_str(timeout=2)
        await phone.send_str("display:request")
        await phone.send_str("files:request")
        self.assertEqual((await phone.receive(timeout=2)).data, 1008)
        self.assertIsNone(self.session.relay)

    async def test_display_requires_fresh_pair(self):
        self.session.display_enabled = True
        phone = await self.connect(PHONE, self.session.code)
        await phone.receive_str(timeout=2)
        await phone.send_bytes(b"\x03[0,0,0,0,null,null,null]")
        await phone.send_str("display:request")
        self.assertEqual(await phone.receive_str(timeout=2), "display:off")
        self.assertEqual((await phone.receive(timeout=2)).data, 1008)

    async def game_request(self):
        backend = Mock()
        self.session.game.factory = Mock(return_value=backend)
        desktop = await self.connect(LOCAL)
        phone = await self.connect(PHONE, (await desktop.receive_json(timeout=2))["code"])
        await phone.receive_str(timeout=2)
        await desktop.receive_json(timeout=2)
        await phone.send_str("game:request")
        token = (await desktop.receive_json(timeout=2))["game"]
        self.assertTrue(token)
        await desktop.send_str("game:allow:stale")
        await phone.send_str("ping")
        self.assertEqual(await phone.receive_str(timeout=2), "pong")
        self.session.game.factory.assert_not_called()
        return desktop, phone, backend, token

    async def game_allow(self):
        desktop, phone, backend, token = await self.game_request()
        await desktop.send_str("game:allow:" + token)
        self.assertEqual(await phone.receive_str(timeout=2), "game:on")
        await phone.send_bytes(bytes([7, 129, 127, 129]))
        await phone.send_str("ping")
        self.assertEqual(await phone.receive_str(timeout=2), "pong")
        backend.apply.assert_called_once_with(129, 127, -127)
        return desktop, phone, backend

    async def test_game_disabled(self):
        phone = await self.connect(PHONE, self.session.code)
        await phone.receive_str(timeout=2)
        await phone.send_str("game:request")
        self.assertEqual(await phone.receive_str(timeout=2), "game:off")

    async def test_game_before_consent(self):
        desktop, phone, backend, token = await self.game_request()
        await phone.send_bytes(bytes([7, 1, 0, 0]))
        self.assertEqual((await phone.receive(timeout=2)).data, 1008)
        backend.apply.assert_not_called()

    async def test_game_stale_release(self):
        desktop, phone, backend = await self.game_allow()
        self.assertEqual((await phone.receive(timeout=2)).type, WSMsgType.CLOSE)
        backend.apply.assert_called_with(0, 0, 0)
        backend.close.assert_called_once()

    async def test_game_owner_lost(self):
        desktop, phone, backend = await self.game_allow()
        await desktop.close()
        self.assertEqual((await phone.receive(timeout=2)).type, WSMsgType.CLOSE)
        backend.apply.assert_called_with(0, 0, 0)
        backend.close.assert_called_once()

    async def test_game_isolation(self):
        desktop, phone, backend = await self.game_allow()
        await phone.send_str("files:request")
        self.assertEqual((await phone.receive(timeout=2)).data, 1008)
        self.assertIsNone(self.session.relay)

    async def test_game_bad_reports(self):
        desktop, phone, backend = await self.game_allow()
        for bad in (b"\x07", b"\x07\x00\x00\x80", b"\x04\x00\x00\x00"):
            with self.assertRaises(ValueError):
                self.session.game.dispatch(bad, Mock())
        await desktop.send_str("game:deny")
        self.assertEqual((await phone.receive(timeout=2)).type, WSMsgType.CLOSE)
        backend.apply.assert_called_with(0, 0, 0)

    def test_game_windows_mapping(self):
        from gamepad import WindowsGamepad
        module = Mock()
        with patch("sys.platform", "win32"), patch.dict("sys.modules", {"vgamepad": module}):
            adapter = WindowsGamepad()
        d = adapter.device
        adapter.apply(65, -127, 127)
        d.press_button.assert_called_once_with(button=module.XUSB_BUTTON.XUSB_GAMEPAD_A)
        d.left_trigger.assert_called_with(value=255)
        d.right_trigger.assert_called_with(value=0)
        d.left_joystick_float.assert_called_once_with(x_value_float=-1, y_value_float=-1)
        d.update.assert_called_once()

    def test_game_linux_mapping(self):
        from gamepad import LinuxGamepad
        module = Mock()
        with patch("sys.platform", "linux"), patch.dict("sys.modules", {"evdev": module}):
            adapter = LinuxGamepad()
        d, e = adapter.device, module.ecodes
        adapter.apply(130, -127, 0)
        d.write.assert_any_call(e.EV_KEY, e.BTN_EAST, 1)
        d.write.assert_any_call(e.EV_KEY, e.BTN_SOUTH, 0)
        d.write.assert_any_call(e.EV_KEY, e.BTN_TR2, 1)
        d.write.assert_any_call(e.EV_ABS, e.ABS_X, -127)
        d.syn.assert_called_once()

    async def test_slow_camera_does_not_block_audio(self):
        from outputs import DeviceQueues
        backend = AsyncMock()
        backend.use_camera = backend.use_mic = True
        waiting = asyncio.Event()
        release = asyncio.Event()

        async def write(value):
            waiting.set()
            await release.wait()

        backend.video.side_effect = write
        devices = DeviceQueues(backend)
        await devices.video(1)
        await asyncio.wait_for(waiting.wait(), 1)
        await devices.video(2)
        await devices.video(3)
        await devices.audio(4)
        await asyncio.sleep(0)
        backend.audio.assert_awaited_once_with(4)
        self.assertEqual(devices.drops, {"video": 1, "audio": 0})
        release.set()
        await asyncio.sleep(0)
        await devices.stop()
        self.assertEqual([call.args[0] for call in backend.video.await_args_list], [1, 3])
        self.assertFalse(devices.workers)
        backend.stop.assert_awaited_once()

    async def test_stale_audio_and_disconnect(self):
        from outputs import DeviceQueues
        backend = AsyncMock()
        backend.use_mic = True
        devices = DeviceQueues(backend)
        for n in range(9):
            await devices.audio(n)
        self.assertEqual(devices.drops["audio"], 5)
        await devices.stop()
        backend.audio.assert_not_awaited()
        devices.pending["audio"].put_nowait((-1, 99))
        await devices.audio(10)
        await asyncio.sleep(0)
        self.assertEqual(devices.drops["audio"], 1)
        backend.audio.assert_awaited_once_with(10)
        await devices.stop()

    async def test_pending_handshakes_bounded(self):
        pending = [await self.connect(PHONE) for _ in range(8)]
        with self.assertRaises(WSServerHandshakeError) as error:
            await self.connect(PHONE)
        self.assertEqual(error.exception.status, 503)
        await pending.pop().close()
        async with asyncio.timeout(2):
            while self.session.connecting == 8:
                await asyncio.sleep(.01)
        phone = await self.connect(PHONE, self.session.code)
        self.assertEqual(await phone.receive_str(timeout=2), "ready")
        await phone.close()
        for ws in pending:
            await ws.close()

    async def test_browser_policy(self):
        for origin, denied in [(PHONE, "display-capture=()"), (LOCAL, "camera=()")]:
            response = await self.clients[origin].get("/", headers=headers(origin))
            self.assertIn(denied, response.headers["Permissions-Policy"])
            self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
            self.assertEqual(response.headers["Cross-Origin-Resource-Policy"], "same-origin")
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])

    async def test_reject_oversized_and_rotate(self):
        code = self.session.code
        phone = await self.connect(PHONE, code)
        await phone.receive_str(timeout=2)
        await phone.send_bytes(b"\x01" + bytes(512 * 1024 + 32))
        self.assertEqual((await phone.receive(timeout=3)).data, 1009)
        async with asyncio.timeout(2):
            while self.session.sender is not None:
                await asyncio.sleep(.01)
        self.assertNotEqual(code, self.session.code)
        self.out.video.assert_not_awaited()

    async def test_hd_requires_consistent_dimensions(self):
        desktop = await self.connect(LOCAL)
        phone = await self.connect(PHONE, (await desktop.receive_json(timeout=2))["code"])
        await phone.receive_str(timeout=2)
        await desktop.receive_json(timeout=2)
        packet = frame((1280, 720))
        await phone.send_bytes(packet)
        self.assertEqual(await desktop.receive_bytes(timeout=2), packet[1:])
        self.assertEqual(self.out.video.await_args.args[0].size, (1280, 720))
        await phone.send_bytes(frame())
        self.assertEqual((await phone.receive(timeout=2)).data, 1007)
        self.out.video.assert_awaited_once()

    async def test_hd_virtual_camera_format(self):
        out = Outputs(camera_device="/dev/video42")
        out.use_camera = True
        out.driver = Mock()
        out.np = Mock()
        await out.video(Image.new("RGB", (1280, 720)))
        out.driver.Camera.assert_called_once_with(width=1280, height=720, fps=30, device="/dev/video42")
        await out.stop()
        out.driver.Camera.return_value.close.assert_called_once()
