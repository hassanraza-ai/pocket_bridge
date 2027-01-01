"""Optional Linux Secret Service storage. No credential in argv, logs or shell."""
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

from linux_av import host_env

TOOL = "/usr/bin/secret-tool"
PREFIX = b"secret-service:v1:"
ITEM = re.compile(rb"secret-service:v1:([0-9a-f]{32})")
KEY = re.compile(rb"[0-9a-f]{64}")


def _call(action, item, data=b""):
    args = [TOOL, action]
    if action == "store":
        args.append("--label=PocketBridge USB phone")
    args.extend(("application", "ai.hassanraza.PocketBridge", "pairing", item.decode("ascii")))
    try:
        result = subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                env=host_env(), timeout=12, check=False)
    except (OSError, subprocess.SubprocessError):
        raise OSError("Desktop keyring unavailable") from None
    if result.returncode:
        raise OSError("Unlock your desktop keyring or forget the unavailable pairing")
    return result.stdout.rstrip(b"\n")


def _write(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        try:
            temp.write(value)
            temp.flush()
            os.fsync(temp.fileno())
            temp.close()
            os.replace(temp.name, path)
        finally:
            Path(temp.name).unlink(missing_ok=True)


def _read(path):
    try:
        st = path.lstat()
    except FileNotFoundError:
        return None
    if not path.is_file() or path.is_symlink() or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise PermissionError("Unsafe tether.key permissions")
    if st.st_size > 128:
        raise ValueError("Invalid tether.key")
    return path.read_bytes()


def is_protected(path):
    try:
        return bool(ITEM.fullmatch(_read(path) or b""))
    except (OSError, ValueError):
        return False


class PairingStore:
    def __init__(self, path):
        self.path = Path(path)
        data = _read(self.path)
        ref = ITEM.fullmatch(data or b"")
        self.item = ref[1] if ref else None
        self.key = _call("lookup", self.item) if self.item else data
        if self.key is not None and not KEY.fullmatch(self.key):
            raise ValueError("Invalid pairing credential")

    def replace(self, key):
        if not KEY.fullmatch(key):
            raise ValueError("Invalid pairing credential")
        if self.item:
            _call("store", self.item, key)
        else:
            _write(self.path, key)
        self.key = key

    def protect(self):
        if self.item:
            return
        if not self.key:
            raise ValueError("Pair a phone before enabling keyring protection")
        ident = secrets.token_hex(16).encode()
        _call("store", ident, self.key)
        try:
            if _call("lookup", ident) != self.key or _read(self.path) != self.key:
                raise OSError("Could not verify migration")
            _write(self.path, PREFIX + ident)
        except (ValueError, OSError):
            try:
                _call("clear", ident)
            except OSError:
                pass
            raise
        self.item = ident


def forget(path):
    data = _read(path)
    item = ITEM.fullmatch(data or b"")
    if item:
        _call("clear", item[1])
    path.unlink(missing_ok=True)
