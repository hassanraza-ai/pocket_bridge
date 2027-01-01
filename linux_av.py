"""Find a dedicated webcam and a user-session Pulse-compatible server."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def host_env():
    # PyInstaller's bundled libraries must not override pacat/pactl dependencies.
    env = os.environ.copy()
    if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
        if env.get("LD_LIBRARY_PATH_ORIG"):
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
        else:
            env.pop("LD_LIBRARY_PATH", None)
    return env


def webcam(root=Path("/sys/devices/virtual/video4linux"), dev=Path("/dev")):
    nodes = []
    for label in root.glob("video*/name"):
        try:
            if label.read_text().strip() == "PocketBridge":
                nodes.append(dev / label.parent.name)
        except OSError:
            continue
    if len(nodes) != 1:
        return None, ("Multiple PocketBridge cameras. Use --camera --camera-device /dev/videoN."
                      if nodes else "Create a v4l2loopback camera named PocketBridge, then restart.")
    if not os.access(nodes[0], os.W_OK):
        return None, f"Check video permissions for {nodes[0]}, then restart."
    return str(nodes[0]), None


def microphone():
    if not all(shutil.which(tool) for tool in ("pactl", "pacat")):
        return "Install pulseaudio-utils and restart for microphone output."
    try:
        subprocess.run(["pactl", "info"], env=host_env(), check=True, timeout=3,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return "Start PipeWire-Pulse or PulseAudio in the desktop session and restart."
    return None


def configure(args):
    node, video = webcam()
    audio = microphone()
    args.camera_device = node
    args.camera = node is not None
    args.mic = audio is None
    print("System camera:", video or node, flush=True)
    print("System microphone:", audio or "ready", flush=True)
    return [problem for problem in (video, audio) if problem]
