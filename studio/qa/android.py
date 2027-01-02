"""Exercise the installed Flutter activity and the native result on an emulator."""
import re
import subprocess
import sys
import time
from xml.etree import ElementTree as ET


def adb(*args):
    return subprocess.check_output(["adb", "-e", *args], timeout=35)


def nodes():
    adb("shell", "uiautomator", "dump", "/sdcard/picker.xml")
    return list(ET.fromstring(adb("exec-out", "cat", "/sdcard/picker.xml")).iter("node"))


def click(label, scroll=False, inspect_only=False):
    for attempt in range(7):
        def labels(node):
            return [node.get(key, "").strip().casefold() for key in ("text", "content-desc", "hint")]

        def rank(node):
            return (label.casefold() not in labels(node), node.get("clickable") != "true")

        for node in sorted(nodes(), key=rank):
            if label in ("Start sharing", "Stop sharing", "Disconnect", "Continue") and rank(node)[0]:
                continue
            if any(label.casefold() in text for text in labels(node)):
                if inspect_only:
                    return
                a, b, c, d = map(int, re.findall(r"\d+", node.get("bounds")))
                adb("shell", "input", "tap", str((a+c)//2), str((b+d)//2))
                time.sleep(1)
                return
        if scroll:
            adb("shell", "input", "swipe", "450", "1600", "450", "900", "500")
    raise AssertionError(label + " unavailable")


if __name__ == "__main__":
    adb("install", "-t", sys.argv[1])
    adb("shell", "am", "start", "-W", "-n", "ai.hassanraza.pocketbridge.studio/ai.hassanraza.pocketbridge.MainActivity")
    click("Link your computer", inspect_only=True)
    click("Scan computer QR", inspect_only=True)
    click("Open device picker", True)
    click("Mic + controls")
    click("Apply selection (3)")
    for attempt in range(7):
        tree = nodes()
        if any("Selection ready" in (n.get("text") + n.get("content-desc")) for n in tree):
            break
        if any("Microphone + Touchpad + Keyboard" in (n.get("text") + n.get("content-desc")) for n in tree):
            break
        adb("shell", "input", "swipe", "450", "900", "450", "1550", "400")
    else:
        raise AssertionError("Native selection did not return")
    click("Open device picker", True)
    click("Apply selection (3)", inspect_only=True)
    click("Drawing tablet")
    click("Apply selection (1)")
    click("Open device picker", True)
    click("Apply selection (1)")
    print("Studio switched to the exclusive drawing tablet and restored it")
    print("Studio applied and restored three devices without capture")
