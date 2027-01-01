"""Only for a disposable Sway compositor. Never run against the user's session."""
import io
import os
import subprocess
import time

from PIL import Image

from second_screen import SwayDisplay, command, jpeg, layout, outputs


def window(output, color):
    command("focus output " + output)
    return subprocess.Popen(["foot", "-o", "colors.background=" + color, "sleep", "60"],
                            stderr=None)


def expect(read, channel):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            data = read()
        except subprocess.CalledProcessError as err:
            if time.monotonic() + .2 >= deadline:
                raise
            time.sleep(.1)
            continue
        with Image.open(io.BytesIO(data)) as img:
            pixel = img.convert("RGB").getpixel((img.width // 2, img.height // 2))
            if pixel[channel] > 170 and max(pixel[i] for i in range(3) if i != channel) < 70:
                return
        time.sleep(.1)
    raise AssertionError(("Window not found", pixel))


def main():
    assert os.getenv("WLR_BACKENDS") == "headless" and os.getenv("GITHUB_ACTIONS") == "true"
    before = layout(outputs())
    first, = before
    assert first.startswith("HEADLESS-")
    command(f"output {first} mode --custom 1280x720")
    before = layout(outputs())
    red = window(first, "dc2020")
    try:
        expect(lambda: jpeg(first), 0)
        for mode in ("wide", "portrait", "compact"):
            display = SwayDisplay()
            try:
                try:
                    display.open(mode)
                except RuntimeError:
                    print("Expected", display.node, display.rect, display.original)
                    print("Actual", layout(outputs()))
                    raise
                assert len(outputs()) == 2
                print("Extended", display.name, display.rect, flush=True)
                blue = window(display.name, "2020dc")
                try:
                    expect(display.frame, 2)
                    expect(lambda: jpeg(first), 0)
                    print("Separate red and blue application windows verified", flush=True)
                finally:
                    blue.terminate()
                    blue.wait(timeout=4)
                # A resize after approval must abort further reads.
                command(f"output {display.name} mode --custom 800x600")
                time.sleep(.3)
                try:
                    display.frame()
                except RuntimeError:
                    pass
                else:
                    raise AssertionError("Unexpected resize was accepted")
            finally:
                display.close()
            time.sleep(.15)
            assert layout(outputs()) == before
            print("Original layout restored", flush=True)
    finally:
        red.terminate()
        red.wait(timeout=4)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print("Isolated compositor diagnostic", exc.stderr, exc.stdout[:256])
        raise
