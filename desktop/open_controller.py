#!/usr/bin/python3 -I
"""Create one fixed controller, drop privileges, then accept bounded reports."""
import os
import pwd
import struct
import subprocess
import sys


def main():
    if os.geteuid() != 0 or len(sys.argv) != 2 or sys.argv[1] not in ("tablet", "game"):
        return 2
    uid = int(os.environ["PKEXEC_UID"])
    if uid <= 0:
        return 2
    user = pwd.getpwuid(uid)
    os.chdir("/")
    os.environ.clear()
    os.environ["PATH"] = "/usr/sbin:/usr/bin:/sbin:/bin"
    sys.path.insert(0, "/usr/lib/pocketbridge/ui")
    from tablet import LinuxTablet
    from gamepad import LinuxGamepad
    if not os.path.exists("/dev/uinput"):
        subprocess.run(["/usr/sbin/modprobe", "uinput"], check=True, timeout=8,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    pen = sys.argv[1] == "tablet"
    device = LinuxTablet() if pen else LinuxGamepad()
    try:
        reader = getattr(device.device, "device", None)
        if reader is not None:
            reader.close()
            device.device.device = None
        os.setgroups([])
        os.setresgid(user.pw_gid, user.pw_gid, user.pw_gid)
        os.setresuid(uid, uid, uid)
        if os.getresuid() != (uid, uid, uid):
            return 3
        packet = struct.Struct("!BHHH" if pen else "!Bbb")
        print("READY", flush=True)
        while data := sys.stdin.buffer.read(packet.size):
            if len(data) != packet.size:
                return 4
            values = packet.unpack(data)
            if pen:
                down, x, y, pressure = values
                if down > 1 or max(x, y) > 32767 or pressure > 1023 or (not down and pressure):
                    return 4
            elif -128 in values[1:]:
                return 4
            device.apply(*values)
    finally:
        device.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
