"""Linux USB tether detection and authenticated, gateway-only announcements."""
import asyncio
from dataclasses import dataclass
import hashlib
import hmac
import ipaddress
import os
from pathlib import Path
import secrets
import socket
import struct
import sys
import tempfile

PORT = 38441
DRIVERS = {"rndis_host", "cdc_ncm", "cdc_ether"}
PRIVATE = tuple(map(ipaddress.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


@dataclass(frozen=True)
class Adapter:
    name: str
    address: str
    gateway: str
    index: int


def candidates(routes, addresses, drivers, selected=None):
    """Require one on-link gateway on an active USB network device."""
    found = set()
    for line in routes.splitlines():
        fields = line.split()
        if len(fields) < 8 or fields[1] != "00000000" or fields[7] != "00000000":
            continue
        name = fields[0]
        if (selected and name != selected) or (not selected and drivers.get(name) not in DRIVERS):
            continue
        if int(fields[3], 16) & 3 != 3:
            continue
        gateway = ipaddress.IPv4Address(struct.pack("=I", int(fields[2], 16)))
        for address, mask, index in addresses.get(name, []):
            link = ipaddress.IPv4Interface(f"{address}/{mask}")
            if (gateway in link.network and gateway != link.ip
                    and any(link.network.subnet_of(block) for block in PRIVATE)):
                found.add(Adapter(name, address, str(gateway), index))
    return next(iter(found)) if len(found) == 1 else None


def detect(selected=None):
    import psutil
    drivers, addresses = {}, {}
    try:
        stats = psutil.net_if_stats()
        routes = Path("/proc/net/route").read_text()
        for name, infos in psutil.net_if_addrs().items():
            if name not in stats or not stats[name].isup or (selected and selected != name):
                continue
            if not selected:
                driver = Path("/sys/class/net") / name / "device/driver"
                drivers[name] = driver.resolve().name
            addresses[name] = [(a.address, a.netmask, socket.if_nametoindex(name))
                               for a in infos if a.family == socket.AF_INET and a.netmask]
        return candidates(routes, addresses, drivers, selected)
    except (OSError, ValueError):
        return None


def key_path():
    return Path.home() / ".config" / "pocketbridge" / "tether.key"


class Trust:
    """One phone. A new successful enrollment replaces its predecessor."""
    def __init__(self, path=None):
        self.path = path or key_path()
        self.key = None
        try:
            st = self.path.lstat()
            if not self.path.is_file() or self.path.is_symlink() or st.st_uid != os.getuid() or st.st_mode & 0o077:
                raise PermissionError("Unsafe tether.key permissions")
            key = self.path.read_bytes()
            if len(key) != 64 or not all(b in b"0123456789abcdef" for b in key):
                raise ValueError("Invalid tether.key")
            self.key = key
        except FileNotFoundError:
            pass

    def enroll(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        key = secrets.token_hex(32).encode()
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as tmp:
            try:
                tmp.write(key)
                tmp.close()
                os.replace(tmp.name, self.path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
        self.key = key
        return key.decode()

    def tag(self, message):
        return hmac.new(self.key, message.encode(), hashlib.sha256).hexdigest()

    def announcement(self, qr, nonce):
        message = f"pbt1|{qr}|{nonce}"
        return f"{message}|{self.tag(message)}".encode()

    def verify(self, qr, nonce, response):
        return bool(self.key and secrets.compare_digest(
            response.encode(), self.tag(f"join|{qr}|{nonce}").encode()))


async def monitor(link, session, selected):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.bind((link.address, 0))
        udp.setblocking(False)
        while detect(selected) == link:
            if not session.sender and session.trust.key:
                data = session.trust.announcement(session.qr_url, session.nonce)
                try:
                    udp.sendto(data, (link.gateway, PORT))
                except OSError:
                    pass  # Detect link loss again before sending another announcement.
            await asyncio.sleep(1.5)


async def serve(args, run):
    if sys.platform != "linux":
        raise SystemExit("Automatic USB tether detection requires Linux. Use --bind on other systems.")
    if args.forget_tether:
        key_path().unlink(missing_ok=True)
        print("Forgot the trusted phone. Restart any running receiver.")
        return
    selected = args.tether_interface
    while True:
        print("Waiting for one USB tether. Enable USB tethering on Android and keep the app open.", flush=True)
        while not (link := detect(selected)):
            if args.check:
                raise SystemExit("No unique USB tether with private IPv4 and a gateway. Check ip route.")
            await asyncio.sleep(1)
        print(f"USB tether active on {link.name}. Mobile internet settings unchanged.", flush=True)
        args.bind = link.address
        try:
            await run(args, link)
        except OSError as exc:
            if detect(selected) == link:
                raise SystemExit(f"Tether unavailable: {exc}") from exc
        if args.check:
            return
        print("Tether changed. Sharing ended.", flush=True)
