"""Read only the pen/gamepad created by the installed helper on a disposable runner."""
from pathlib import Path
import os
import struct
import subprocess
import sys
import time

from evdev import InputDevice, ecodes as e

if __name__ == "__main__":
    assert os.getuid() == 0 and os.environ["PB_DISPOSABLE_INPUT"] == "1"
    uid = int(sys.argv[1])
    for kind, name, report, expected in [
        ("tablet", "PocketBridge Pen", struct.pack("!BHHH", 1, 500, 990, 617), (e.EV_ABS, e.ABS_PRESSURE, 617)),
        ("game", "PocketBridge Gamepad", struct.pack("!Bbb", 1, -42, 23), (e.EV_ABS, e.ABS_X, -42))
    ]:
        with subprocess.Popen(["/usr/lib/pocketbridge/ui/open_controller.py", kind],
                              env={"PKEXEC_UID": str(uid)}, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as proc:
            assert proc.stdout.readline() == b"READY\n"
            status = Path(f"/proc/{proc.pid}/status").read_text()
            line = next(x for x in status.splitlines() if x.startswith("Uid:"))
            assert list(map(int, line.split()[1:])) == [uid]*4
            node = next(p for p in Path("/sys/class/input").glob("event*/device/name")
                        if p.read_text().strip() == name)
            reader = InputDevice("/dev/input/" + node.parent.parent.name)
            try:
                proc.stdin.write(report)
                proc.stdin.flush()
                time.sleep(.2)
                assert expected in {(x.type, x.code, x.value) for x in reader.read()}
            finally:
                reader.close()
                proc.stdin.close()
            assert proc.wait(timeout=5) == 0
            print(name, "fixed device, privilege drop and event readback passed")
