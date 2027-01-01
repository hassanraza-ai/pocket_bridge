"""Current Android readings only. Never cache coordinate pairs here."""
import json
import math
import time

EXPIRY = {"motion": 1, "battery": 35, "location": 20, "light": 12, "proximity": 12}
LIMITS = {"motion": 65, "battery": 3, "location": 5, "light": 12, "proximity": 12, "orientation": 4}


def extension(body):
    if len(body) > 180:
        raise ValueError("Oversize sensor packet")
    item = json.loads(body.decode("utf8"))
    if not isinstance(item, list) or len(item) != 3:
        raise ValueError("Invalid sensor packet")
    kind, ms, value = item
    if (not isinstance(kind, str) or kind not in LIMITS or type(ms) is not int or
            not 0 <= ms < 2 ** 53):
        raise ValueError("Invalid sensor or timestamp")
    if value is None and kind in EXPIRY:
        return "off", kind
    if kind == "orientation" and isinstance(value, list) and len(value) == 3:
        rotation, accel, gyro = value
        if (type(rotation) is int and 0 <= rotation <= 3 and
                all(x is None or type(x) is int and -1 <= x <= 3 for x in (accel, gyro))):
            return kind, value
    if (kind in ("light", "proximity") and type(value) in (float, int)
            and 0 <= value <= (1e7 if kind == "light" else 1e5)):
        return kind, [ms, value]
    raise ValueError("Invalid sensor reading")


def display_motion(values, turns):
    result = list(values)
    for i in (1, 5):
        x, y = values[i:i+2]
        if None not in (x, y):
            result[i:i+2] = ((x, y), (-y, x), (-x, -y), (y, -x))[turns]
        elif turns:
            result[i:i+2] = [None, None]
    return result


class Readings:
    def __init__(self):
        self.clear()

    def clear(self):
        self.last = {}
        self.counts = {}
        self.disabled = set()
        self.orientation = [0, None, None]
        self.hz = self.interval = None

    def revoke(self, kind):
        self.disabled.add(kind)
        self.last.pop(kind, None)
        if kind == "motion":
            self.orientation = [0, None, None]
            self.interval = self.hz = None

    def put(self, kind, value):
        if ("motion" if kind == "orientation" else kind) in self.disabled:
            return False
        now = time.monotonic()
        start, n = self.counts.get(kind, (now, 0))
        if now - start >= 1:
            start, n = now, 0
        if n >= LIMITS[kind]:
            return False
        self.counts[kind] = start, n + 1
        if kind == "orientation":
            self.orientation = value
            return True
        if kind == "motion":
            if self.interval is None or now - self.last[kind][0] > 1:
                self.interval, self.hz = (now, 0), None
            else:
                # Count intervals between samples. The first sample establishes time zero.
                t, count = self.interval
                if now - t >= 1:
                    self.hz = round((count + 1) / (now - t))
                    self.interval = now, 0
                else:
                    self.interval = t, count + 1
        self.last[kind] = now, value[2] if kind == "location" else value
        return True

    def labels(self):
        now = time.monotonic()
        lines = []
        for kind, (when, value) in self.last.items():
            if now - when > EXPIRY[kind]:
                lines.append(kind.title() + " · stale")
            elif kind == "battery":
                lines.append(f"Battery {value[0]}%" + (" · charging" if value[1] else ""))
            elif kind == "location":
                lines.append(f"Location · ±{math.ceil(value)} m")
            elif kind == "motion":
                sample = display_motion(value, self.orientation[0])
                def axes(offset):
                    return "  ".join("—" if x is None else f"{x:.1f}" if abs(x) < 10000
                                     else f"{x:.1e}" for x in sample[offset:offset+3])
                rate = f" · {self.hz} Hz" if self.hz is not None else ""
                lines.append(f"Motion{rate}   {axes(1)} m/s²")
                lines.append(f"Rotation   {axes(4)} °/s")
                if any(x is not None for x in self.orientation[1:]):
                    levels = {None: "—", -1: "no contact", 0: "unreliable", 1: "low", 2: "medium", 3: "high"}
                    ratings = " / ".join(levels[x] for x in self.orientation[1:])
                    lines.append("Accuracy · accel / gyro    " + ratings)
            else:
                unit = "lux" if kind == "light" else "cm"
                lines.append(f"{kind.title()} · {value[1]:.1f} {unit}")
        return lines
