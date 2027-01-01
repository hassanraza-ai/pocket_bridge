#!/usr/bin/python3 -I
"""Small fixed-action administrator helper, installed root-owned by the DEB."""
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

SERVICE = "pocketbridge-camera.service"
TOOLS = "/usr/sbin:/usr/bin:/sbin:/bin"
ENV = {"PATH": TOOLS, "HOME": "/root", "LC_ALL": "C", "DEBIAN_FRONTEND": "noninteractive"}
ACTIONS = ("install", "install-boot", "disable-boot")
MODULE = Path("/sys/module/v4l2loopback")
NODES = Path("/sys/devices/virtual/video4linux")


def run(*args, check=True):
    return subprocess.run(args, check=check, stdin=subprocess.DEVNULL, cwd="/", env=ENV)


def supported():
    try:
        return platform.freedesktop_os_release()["ID"] in ("debian", "ubuntu") and bool(
            shutil.which("apt-get", path=TOOLS))
    except (KeyError, OSError):
        return False


def camera_names():
    try:
        return [n.read_text().strip() for n in NODES.glob("video*/name")]
    except OSError:
        return []


def packages():
    result = []
    if not MODULE.exists() and run("modinfo", "-k", platform.release(), "v4l2loopback",
                                   check=False).returncode:
        kernel = platform.release()
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.+_-]*", kernel):
            raise ValueError("Unsupported kernel name")
        if not Path("/lib/modules", kernel, "build", "Makefile").is_file():
            result.append("linux-headers-" + kernel)
        result.append("v4l2loopback-dkms")
    if not all(shutil.which(tool, path=TOOLS) for tool in ("pacat", "pactl")):
        result.append("pulseaudio-utils")
    return result


def apply(action):
    if action not in ACTIONS or not supported():
        return 10
    if action == "disable-boot":
        return 0 if run("systemctl", "disable", SERVICE, check=False).returncode == 0 else 15
    missing = packages()
    if missing:
        # Let the system package manager enforce repository trust and dependencies.
        result = run("apt-get", "--no-remove", "--no-install-recommends", "-y",
                     "install", *missing, check=False)
        if result.returncode:
            return 11
    if not MODULE.exists():
        loaded = run("modprobe", "--first-time", "v4l2loopback", "devices=1",
                     "card_label=PocketBridge", "exclusive_caps=1", check=False)
        if loaded.returncode and not MODULE.exists():
            return 12
    # Never replace or unload a user's existing loopback module.
    if camera_names().count("PocketBridge") != 1:
        return 13
    if action == "install-boot":
        if run("systemctl", "enable", SERVICE, check=False).returncode:
            return 15
    return 0


def main():
    if os.geteuid() != 0 or len(sys.argv) != 2 or sys.argv[1] not in ACTIONS:
        return 10
    os.chdir("/")
    os.umask(0o022)
    try:
        return apply(sys.argv[1])
    except (OSError, ValueError, subprocess.SubprocessError):
        return 14


if __name__ == "__main__":
    sys.exit(main())
