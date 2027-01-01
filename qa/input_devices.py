"""Read back only our own virtual devices in a disposable runner."""
import os
import time
from pathlib import Path

from evdev import InputDevice, ecodes as e
from gamepad import LinuxGamepad
from tablet import LinuxTablet
from touchpad import LinuxPointer
from remote_input import LinuxKeyboard, LinuxButtons, BUTTONS, parse_keys


def readback(factory, name, report, required):
    output = factory()
    try:
        reader = None
        for _ in range(40):
            for entry in Path("/sys/class/input").glob("event*/device/name"):
                if entry.read_text().strip() == name:
                    reader = InputDevice("/dev/input/" + entry.parent.parent.name)
                    break
            if reader:
                break
            time.sleep(.05)
        assert reader and reader.name == name
        try:
            report(output)
            time.sleep(.1)
            actual = {(ev.type, ev.code, ev.value) for ev in reader.read()}
            assert required <= actual, (name, required - actual)
            print(name, "verified", len(required), "event values", flush=True)
        finally:
            reader.close()
    finally:
        output.close()


if __name__ == "__main__":
    assert os.environ.get("PB_DISPOSABLE_INPUT") == "1"
    readback(LinuxPointer, "PocketBridge Touchpad", lambda d: (d.apply(0, 18, -9), d.apply(4, 0, 0), d.apply(5, 0, 0)),
             {(e.EV_REL, e.REL_X, 18), (e.EV_REL, e.REL_Y, -9),
              (e.EV_KEY, e.BTN_LEFT, 1), (e.EV_KEY, e.BTN_LEFT, 0)})
    readback(LinuxGamepad, "PocketBridge Gamepad",
             lambda d: (d.apply(1, -91, 55), d.apply(0, 0, 0)),
             {(e.EV_KEY, e.BTN_SOUTH, 1), (e.EV_KEY, e.BTN_SOUTH, 0),
              (e.EV_ABS, e.ABS_X, -91), (e.EV_ABS, e.ABS_Y, 55)})
    readback(LinuxTablet, "PocketBridge Pen",
             lambda d: (d.apply(1, 500, 990, 617), d.apply(0, 500, 990, 0)),
             {(e.EV_KEY, e.BTN_TOUCH, 1), (e.EV_KEY, e.BTN_TOUCH, 0),
              (e.EV_ABS, e.ABS_PRESSURE, 617), (e.EV_ABS, e.ABS_PRESSURE, 0),
              (e.EV_ABS, e.ABS_X, 500), (e.EV_ABS, e.ABS_Y, 990)})

    readback(LinuxKeyboard, "PocketBridge Keyboard",
             lambda d: d.type_keys(parse_keys(b"\x0b\x00A!") + parse_keys(bytes([11, 5]))),
             {(e.EV_KEY, code, value) for code in (e.KEY_A, e.KEY_1, e.KEY_LEFT, e.KEY_LEFTSHIFT)
              for value in (0, 1)})

    for mode, codes in (("slides", (e.KEY_PAGEUP, e.KEY_PAGEDOWN, e.KEY_B, e.KEY_ESC)),
                        ("media", (e.KEY_NEXTSONG, e.KEY_PREVIOUSSONG, e.KEY_PLAYPAUSE, e.KEY_STOPCD))):
        readback(lambda: LinuxButtons(mode), "PocketBridge " + mode.capitalize(),
                 lambda d: d.type_keys([(key, False) for key in BUTTONS[mode].values()]),
                 {(e.EV_KEY, code, value) for code in codes for value in (0, 1)})
