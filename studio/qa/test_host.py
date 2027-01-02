"""Exercise the desktop bridge without a network, a display, or GTK."""
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace as NS
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from linux_host import snapshot, Controls


class BridgeTest(unittest.TestCase):
    def setUp(self):
        button = NS(get_sensitive=lambda: True, get_visible=lambda: True)
        self.window = NS(last_report=time.monotonic(), local_link=None, pair_ticket=None,
                         screen_ticket=None, speaker_ticket=None, input_state="active",
                         offer=None, check_ready=True, check=None, call_button=button, stop=button,
                         input_kind="remote", rates=NS(camera=29.95, mic=50))
        self.event = dict(phase="live", at=10, peak=.25, expected=["video", "audio"],
                          arrivals={"audio": 7, "video": 9.95}, drops={"video": 1, "audio": 0})

    def read(self):
        return json.loads(snapshot(self.window, self.event))

    def test_old_request_cannot_approve_replacement(self):
        calls = []
        button = NS(get_visible=lambda: True, get_sensitive=lambda: True,
                    get_label=lambda: "Approve", clicked=lambda: calls.append(1))
        w = self.window
        w.stack = NS(get_visible_child_name=lambda: "pair")
        w.phase, w.pair_ticket, w.radio_ticket, w.permission = "pair", "one", None, None
        w.receiver, w.accept_pair, w.decline_pair = NS(child=None), button, button
        w.screen_size = w.radio_list = button
        controls = Controls()
        controls.base = ()
        rev = controls.view(w)["revision"]
        w.pair_ticket = "two"
        controls.invoke(w, f"{rev}/accept_pair/0")
        self.assertEqual(calls, [])
        current = controls.view(w)["revision"]
        controls.invoke(w, f"{current}/accept_pair/0")
        controls.invoke(w, f"{current}/accept_pair/0")
        self.assertEqual(calls, [1])

    def test_activity(self):
        data = self.read()
        self.assertEqual(data["input"], "Mouse & keyboard")
        self.assertEqual(data["level"], .5)
        self.assertLess(data["video"]["age"], 100)
        self.assertEqual(data["audio"]["age"], 2000)
        self.assertTrue(data["test"])
        self.window.last_report -= 4
        data = self.read()
        self.assertEqual(data["phase"], "stale")
        self.assertEqual(data["audio"]["on"], 0)
        self.assertFalse(data["test"])

    def test_private_fields_stay_native(self):
        self.event.update(jpeg=b"secret", code="secret", ticket="secret", readings=["secret"])
        self.window.input_kind = "secret"
        self.window.offer = {"phase": "idle", "item": "secret"}
        self.assertFalse(self.read()["pending"])
        self.window.offer["phase"] = "review"
        self.assertTrue(self.read()["pending"])
        self.assertNotIn(b"secret", snapshot(self.window, self.event))

    def test_idle_and_missing_media(self):
        self.event = {"phase": "waiting"}
        self.assertEqual(self.read()["video"]["on"], 0)
        self.event.update(phase="live", expected=["audio"], drops=dict(audio=0))
        self.assertEqual(self.read()["audio"]["age"], 0xffffffff)
        self.assertFalse(self.read()["video"]["on"])


if __name__ == "__main__":
    unittest.main()
