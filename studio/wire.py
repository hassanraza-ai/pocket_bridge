"""One state value per authenticated socket. Never pass credentials through FFI."""
import ctypes
from pathlib import Path
import sys

path = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
lib = ctypes.CDLL(str(path / "libpocket_core.so"))
step = lib.pb_link
step.argtypes = [ctypes.c_uint32] * 4
step.restype = ctypes.c_uint32


class Wire:
    def __init__(self):
        self.phase = 0

    def advance(self, event, expired=False):
        self.phase = step(self.phase, event, int(expired), 1)
        return self.phase != 4

    @property
    def standby(self):
        return self.phase == 3
