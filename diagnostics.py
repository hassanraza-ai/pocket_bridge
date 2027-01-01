"""Local receiver setup checks. Never opens a capture device or accepts a connection."""
import importlib.util
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys


def verify_identity(server, pem, address):
    # Use a loopback-in-memory handshake to check the configured certificate
    # against the selected IP. The phone must still trust its issuing authority.
    client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client.load_verify_locations(cadata=pem)
    client.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    cin, cout, sin, sout = [ssl.MemoryBIO() for _ in range(4)]
    endpoints = [(client.wrap_bio(cin, cout, server_hostname=address), cout, sin),
                 (server.wrap_bio(sin, sout, server_side=True), sout, cin)]
    done = set()
    for _ in range(12):
        for endpoint, src, dst in endpoints:
            if endpoint not in done:
                try:
                    endpoint.do_handshake()
                    done.add(endpoint)
                except ssl.SSLWantReadError:
                    pass
            if src.pending:
                dst.write(src.read())
        if len(done) == 2:
            return
    raise ssl.SSLError("Local certificate check did not finish")


def check(args, tls, pem):
    errors = []

    def report(label, problem=None):
        if problem:
            errors.append(label)
            print(f"FAIL  {label} — {problem}")
        else:
            print(f"OK    {label}")

    try:
        verify_identity(tls, pem, args.bind)
        report("Server certificate matches the selected IP and is in date")
    except (OSError, ValueError) as exc:
        report("Server certificate", str(exc))

    for address, port in [(args.bind, 8443), ("127.0.0.1", 8765)]:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((address, port))
                report(f"Bind {address}:{port}")
            except OSError as exc:
                report(f"Bind {address}:{port}", str(exc))

    optional = set()
    if args.touchpad == "desktop":
        optional.add("pynput")
        if sys.platform.startswith("linux") and os.environ.get("XDG_SESSION_TYPE") == "wayland":
            report("Desktop pointer", "Select --touchpad uinput for Wayland")
    if "uinput" in (args.touchpad, args.gamepad):
        optional.add("evdev")
        report("Linux uinput access", None if sys.platform.startswith("linux")
               and os.access("/dev/uinput", os.W_OK) else "Requires Linux with user access to /dev/uinput")
    if args.gamepad == "xbox":
        optional.add("vgamepad")
        report("Windows gamepad platform", None if sys.platform == "win32" else "Requires Windows")
    for package in sorted(optional):
        report(package, None if importlib.util.find_spec(package) else
               "Optional module unavailable. Review device prerequisites in README.md")
    if args.camera:
        for package in ["numpy", "pyvirtualcam"]:
            report(package, None if importlib.util.find_spec(package) else
                   "Install requirements-camera.txt")
        if sys.platform.startswith("linux"):
            if args.camera_device:
                report("Selected video node", None if os.access(args.camera_device, os.W_OK)
                       else "Check the selected device path and permissions")
            names = list(Path("/sys/class/video4linux").glob("video*/name"))
            report("Linux video nodes", None if names else "Check the v4l2loopback module")
        print("INFO  Verify the virtual camera backend by running a camera test.")

    if args.mic:
        if not sys.platform.startswith("linux"):
            report("Linux audio", "Use --cable with a virtual audio device on this platform")
        else:
            report("pacat", None if shutil.which("pacat") else "Install PulseAudio utilities")
            try:
                subprocess.run(["pactl", "info"], capture_output=True, check=True, timeout=4)
                report("Pulse-compatible server")
            except (OSError, subprocess.SubprocessError) as exc:
                report("Pulse-compatible server", str(exc))
    if args.cable is not None:
        try:
            if args.cable < 0:
                raise ValueError("Choose a nonnegative output ID")
            import sounddevice as sd
            sd.check_output_settings(device=args.cable, channels=2, dtype="int16", samplerate=48000)
            report("Audio output " + sd.query_devices(args.cable, "output")["name"])
        except Exception as exc:
            report("Virtual cable", str(exc))

    print("INFO  Phone trust, tether reachability and live devices need separate checks.")
    return not errors
