"""Read-only Windows inventory. Never pick the default audio output implicitly."""
import re
import sys

VIDEO_SOURCES = r"CLSID\{860BB310-5D01-11D0-BD3B-00A0C911CE86}\Instance"
CAMERAS = {"OBS Virtual Camera", "Unity Video Capture"}


def camera_names():
    import winreg
    names = []
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, VIDEO_SOURCES) as root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    with winreg.OpenKey(root, winreg.EnumKey(root, i)) as key:
                        value, kind = winreg.QueryValueEx(key, "FriendlyName")
                        if kind == winreg.REG_SZ and value in CAMERAS:
                            names.append(value)
                except OSError:
                    continue
    except OSError:
        return []
    return sorted(name for name in CAMERAS if names.count(name) == 1)


def cable_candidates(sd):
    # Show only explicit cable playback endpoints with validated stereo settings.
    result = {}
    hosts = sd.query_hostapis()
    for index, info in enumerate(sd.query_devices()):
        name = info["name"]
        if (info["max_output_channels"] < 2 or
                not re.fullmatch(r"CABLE(?:-[A-D])? Input \(VB-Audio (?:Virtual Cable|Cable [A-D])\)", name)):
            continue
        try:
            sd.check_output_settings(device=index, channels=2, dtype="int16", samplerate=48000)
        except (ValueError, sd.PortAudioError):
            continue
        result[index] = (name, hosts[info["hostapi"]]["name"])
    return result


def inventory():
    if sys.platform != "win32":
        raise RuntimeError("Windows required")
    cameras = camera_names()
    try:
        import sounddevice
        try:
            cables = cable_candidates(sounddevice)
        except sounddevice.PortAudioError:
            cables = {}
    except (ImportError, OSError, RuntimeError, ValueError):
        cables = {}
    return cameras, cables


def describe(cameras, cables):
    print("Windows device preview | Optional installed backends only")
    for idx, name in enumerate(cameras, 1):
        print(f"  Camera {idx}. {name}")
    if not cameras:
        print("  No supported OBS or Unity Capture registration found.")
    for idx, (name, host) in cables.items():
        print(f"  Audio {idx}. {name} [{host}]")
    if not cables:
        print("  No compatible VB-Audio cable playback endpoint found.")
    print("Preview and pairing work without drivers. No drivers will be installed.")


def choose(args, read=input):
    cameras, cables = inventory()
    describe(cameras, cables)
    if cameras:
        value = read("Camera number, or Enter to skip > ").strip()
        if value in {str(i) for i in range(1, len(cameras)+1)}:
            args.extend(["--camera", "--camera-device", cameras[int(value)-1]])
        elif value:
            print("Camera skipped. Unknown selection.")
    if cables:
        value = read("Audio number for phone microphone, or Enter to skip > ").strip()
        if value in {str(i) for i in cables}:
            label, host = cables[int(value)]
            print(f"Route phone audio to {label} [{host}]. Select the matching recording side in your call.")
            if read("Confirm this cable? [y/N] ").strip().lower() == "y":
                if inventory()[1].get(int(value)) != (label, host):
                    raise RuntimeError("Audio inventory changed. Restart and choose again.")
                args.extend(["--cable", value])
        elif value:
            print("Audio skipped. Unknown selection.")
    if read("Allow touchpad requests with separate dashboard approval? [y/N] ").strip().lower() == "y":
        args.extend(["--touchpad", "desktop"])
