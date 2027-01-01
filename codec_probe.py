"""Optional FFmpeg comparison. Generates a moving test card and a mono tone in memory."""
import argparse
import json
import shutil
import subprocess
import time


def probe(ffmpeg, seconds=10):
    video = "testsrc2=size=640x480:rate=15"
    audio = "sine=frequency=500:sample_rate=48000"
    cases = {
        "mjpeg": (video, ["-c:v", "mjpeg", "-q:v", "6", "-f", "mjpeg"]),
        "vp8": (video, ["-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "6",
                        "-lag-in-frames", "0", "-g", "30", "-b:v", "1200k", "-f", "ivf"]),
        "pcm": (audio, ["-c:a", "pcm_s16le", "-f", "s16le"]),
        "opus": (audio, ["-c:a", "libopus", "-b:a", "48k", "-frame_duration", "20", "-f", "opus"]),
    }
    result = {}
    base = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error"]
    for name, (source, options) in cases.items():
        cmd = base + ["-f", "lavfi", "-i", source, "-t", str(seconds), "-threads", "1"]
        start = time.perf_counter()
        encoded = subprocess.check_output(cmd + options + ["pipe:1"], timeout=90)
        elapsed = time.perf_counter() - start
        # Decode the result as well. No display, microphone, file or playback device is opened.
        source_options = ["-f", "s16le", "-ar", "48000", "-ac", "1"] if name == "pcm" else []
        subprocess.run(base + ["-xerror"] + source_options + ["-i", "pipe:0", "-f", "null", "-"],
                       input=encoded, check=True, timeout=90)
        result[name] = {"bytes": len(encoded), "kbps": round(len(encoded) * 8 / seconds / 1000, 1),
                        "encode_wall_ms": round(1000 * elapsed, 1)}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, choices=range(1, 31), default=10)
    args = parser.parse_args()
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        parser.error("FFmpeg with lavfi, libvpx and libopus is required")
    print(json.dumps(probe(ffmpeg, args.seconds), indent=2))
