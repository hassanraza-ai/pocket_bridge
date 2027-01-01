"""Android typing to a locally approved Linux session. No key or text history."""
import time

from touchpad import Touchpad

# Wire codes are deliberately small, with no arbitrary modifiers or key-down state.
SPECIAL = ("Enter", "BackSpace", "Tab", "Escape", "Left", "Right", "Up", "Down",
           "Delete", "Home", "End", "Page_Up", "Page_Down")
SHORTCUTS = "acvxzf"
MAX_TEXT = 96
BUTTONS = {
    "slides": {0: "Page_Down", 1: "Page_Up", 2: "b", 3: "Escape"},
    "media": {16: "PlayPause", 17: "Previous", 18: "Next", 19: "Stop"},
}
MEDIA_SYMBOLS = {"PlayPause": 0x1008ff14, "Stop": 0x1008ff15,
                 "Previous": 0x1008ff16, "Next": 0x1008ff17}
BUTTON_CODES = {"Page_Down": "PAGEDOWN", "Page_Up": "PAGEUP", "b": "B", "Escape": "ESC",
                "PlayPause": "PLAYPAUSE", "Previous": "PREVIOUSSONG", "Next": "NEXTSONG", "Stop": "STOPCD"}


def parse_keys(packet):
    if len(packet) < 2 or packet[0] != 11:
        raise ValueError("Invalid key packet")
    op = packet[1]
    if op == 0:
        body = packet[2:]
        if not 1 <= len(body) <= MAX_TEXT or any(c < 32 or c > 126 for c in body):
            raise ValueError("Expected one line of printable ASCII")
        return [(chr(c), False) for c in body]
    if len(packet) == 2:
        if 1 <= op <= len(SPECIAL):
            return [(SPECIAL[op-1], False)]
        if 32 <= op < 32 + len(SHORTCUTS):
            return [(SHORTCUTS[op-32], True)]
    raise ValueError("Unsupported key")


class Strokes:
    def type_keys(self, keys):
        # Resolve the whole line before emitting anything.
        plan = [self.resolve(name, ctrl) for name, ctrl in keys]
        try:
            for code, modifier in plan:
                try:
                    if modifier:
                        self.event(modifier, True)
                    try:
                        self.event(code, True)
                    finally:
                        self.event(code, False)
                finally:
                    if modifier:
                        self.event(modifier, False)
        finally:
            self.flush()


class XKeyboard(Strokes):
    """Use the active X server's base and Shift levels. Never remap its keys."""
    def __init__(self):
        from Xlib import display, X, XK
        from Xlib.ext import xtest
        self.d = display.Display()
        self.X, self.XK, self.xtest = X, XK, xtest
        if not self.d.has_extension("XTEST"):
            self.close()
            raise RuntimeError("XTEST unavailable")

    def resolve(self, name, ctrl):
        symbol = MEDIA_SYMBOLS.get(name) or (ord(name) if len(name) == 1 else self.XK.string_to_keysym(
            "Return" if name == "Enter" else name))
        if not symbol:
            raise ValueError("No matching keysym")
        for code, level in self.d.keysym_to_keycodes(symbol):
            if level in (0, 1) and not (level and ctrl):
                modifier = (self.XK.XK_Control_L if ctrl else self.XK.XK_Shift_L if level else None)
                mod = self.d.keysym_to_keycode(modifier) if modifier else None
                if modifier and not mod:
                    break
                return code, mod
        raise ValueError("Unsupported desktop keyboard layout")

    def type_keys(self, keys):
        mask = self.d.screen().root.query_pointer().mask
        if mask & (self.X.ShiftMask | self.X.LockMask | self.X.ControlMask | self.X.Mod1Mask | self.X.Mod4Mask | self.X.Mod5Mask):
            raise ValueError("Release modifiers and turn off Caps Lock")
        super().type_keys(keys)

    def event(self, code, pressed):
        self.xtest.fake_input(self.d, self.X.KeyPress if pressed else self.X.KeyRelease, code)

    def flush(self):
        self.d.sync()

    def close(self):
        self.d.close()


class LinuxKeyboard(Strokes):
    """uinput generates physical US keyboard positions. Desktop layout must match."""
    def __init__(self):
        from evdev import UInput, ecodes as e
        self.e = e
        self.mapping = {}
        def add(base, shifted, key):
            code = getattr(e, "KEY_" + key)
            self.mapping[base] = code, None
            if shifted:
                self.mapping[shifted] = code, e.KEY_LEFTSHIFT
        for char in "abcdefghijklmnopqrstuvwxyz":
            add(char, char.upper(), char.upper())
        for char, shifted in zip("1234567890", "!@#$%^&*()"):
            add(char, shifted, char)
        for char, shifted, label in (
                (" ", None, "SPACE"), ("-", "_", "MINUS"), ("=", "+", "EQUAL"),
                ("[", "{", "LEFTBRACE"), ("]", "}", "RIGHTBRACE"), ("\\", "|", "BACKSLASH"),
                (";", ":", "SEMICOLON"), ("'", '"', "APOSTROPHE"), ("`", "~", "GRAVE"),
                (",", "<", "COMMA"), (".", ">", "DOT"), ("/", "?", "SLASH")):
            add(char, shifted, label)
        for name in SPECIAL:
            add(name, None, "ESC" if name == "Escape" else name.replace("_", "").upper())
        codes = {code for code, _ in self.mapping.values()} | {e.KEY_LEFTCTRL, e.KEY_LEFTSHIFT}
        self.device = UInput({e.EV_KEY: sorted(codes)}, name="PocketBridge Keyboard")

    def resolve(self, name, ctrl):
        code, shift = self.mapping[name]
        return code, self.e.KEY_LEFTCTRL if ctrl else shift

    def event(self, code, pressed):
        self.device.write(self.e.EV_KEY, code, int(pressed))
        self.device.syn()

    def flush(self):
        pass

    def close(self):
        self.device.close()


class LinuxButtons(LinuxKeyboard):
    """Advertise only the four keys approved for this session."""
    def __init__(self, mode):
        from evdev import UInput, ecodes as e
        self.e = e
        self.mapping = {key: (getattr(e, "KEY_" + BUTTON_CODES[key]), None)
                        for key in BUTTONS[mode].values()}
        self.device = UInput({e.EV_KEY: [code for code, _ in self.mapping.values()]},
                             name="PocketBridge " + mode.capitalize())


class DesktopInput:
    def __init__(self, keyboard, pointer):
        self.keyboard = keyboard()
        try:
            self.mouse = pointer() if pointer else None
        except Exception:
            self.keyboard.close()
            raise

    def apply(self, action, x, y):
        if self.mouse is None:
            raise ValueError("Pointer not approved")
        self.mouse.apply(action, x, y)

    def close(self):
        try:
            if self.mouse:
                self.mouse.close()
        finally:
            self.keyboard.close()


class Remote(Touchpad):
    def reset(self):
        super().reset()
        self.mode = None
        self.start = self.spent = 0

    def ask(self, mode):
        if mode not in ("remote", "keys", "slides", "media") or not self.request():
            return False
        self.allow_drag = True
        self.mode = mode
        return True

    def dispatch(self, packet):
        if not self.backend:
            raise ValueError("Typing requires approval")
        if self.mode in BUTTONS:
            allowed = BUTTONS[self.mode]
            if len(packet) != 2 or packet[0] != 14 or packet[1] not in allowed:
                raise ValueError("Not a button in this mode")
            now = time.monotonic()
            if now - self.last_button < .12:
                raise ValueError("Control rate exceeded")
            self.last_button = now
            self.backend.keyboard.type_keys([(allowed[packet[1]], False)])
            return
        if packet[:1] == b"\x04" and self.mode == "remote":
            return super().dispatch(packet)
        keys = parse_keys(packet)
        now = time.monotonic()
        if now - self.start >= 1:
            self.start, self.spent = now, 0
        self.spent += len(keys)
        if self.spent > 160:
            raise ValueError("Typing rate exceeded")
        self.backend.keyboard.type_keys(keys)
