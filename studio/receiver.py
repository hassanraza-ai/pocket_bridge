"""Prepare a disposable receiver tree. Keep the installed DEB untouched."""
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
if root == here.parent or root in here.parents or not (root / "bridge.py").is_file():
    raise SystemExit("Provide an extracted copy outside the checkout")
shutil.copy(here / "wire.py", root / "studio_wire.py")
shutil.copy(here / "core/target/release/libpocket_core.so", root)
target = root / "bridge.py"
source = target.read_text()
for before, after in [
    ("class Session:", """from studio_wire import Wire


class Session:
    @property
    def standby(self):
        return self.wire.standby
"""),
    ("        self.standby = False\n        self.idle_timeout", "        self.wire = Wire()\n        self.idle_timeout"),
    ("        self.standby = False\n        self.idle_until = None\n        self.pair_error", """        self.wire.advance(6)
        self.wire = Wire()
        self.idle_until = None
        self.pair_error"""),
    ("            self.standby = auto", """            if not self.wire.advance(2 if auto else 1):
                return await close(ws, 1008)"""),
    ("if self.idle_until is not None and time.monotonic() >= self.idle_until:",
     "if not self.wire.advance(7, self.idle_until is not None and time.monotonic() >= self.idle_until):"),
    ("                    await self.stop_tools(switching=True)", """                    if not self.wire.advance(3):
                        return await close(ws, 1008)
                    await self.stop_tools(switching=True)"""),
    ("                    self.standby = True", """                    if not self.wire.advance(4):
                        return await close(ws, 1008)"""),
    ("                    self.standby = False", """                    if not self.wire.advance(5):
                        return await close(ws, 1008)"""),
]:
    assert source.count(before) == 1, before
    source = source.replace(before, after)
compile(source, "bridge.py", "exec")
target.write_text(source)
