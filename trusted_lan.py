"""One explicitly selected Linux interface, one local pairing, no saved trust."""
import asyncio
from dataclasses import dataclass
import ipaddress
import json
from pathlib import Path
import re
import socket
import subprocess
import time


PRIVATE = tuple(map(ipaddress.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


@dataclass(frozen=True)
class Link:
    name: str
    index: int
    address: str
    network: ipaddress.IPv4Network
    carrier: str

    def permits(self, peer):
        try:
            address = ipaddress.IPv4Address(peer)
        except (ValueError, TypeError):
            return False
        return (address in self.network and str(address) != self.address
                and address not in (self.network.network_address, self.network.broadcast_address))


def generation(name):
    try:
        return (Path("/sys/class/net") / name / "carrier_changes").read_text().strip()
    except OSError:
        return ""


def candidates(rows):
    links = []
    occupied = []
    for row in rows:
        name = row["ifname"]
        flags = row["flags"]
        addresses = [a for a in row["addr_info"] if a["family"] == "inet"]
        if "UP" not in flags:
            continue
        occupied.extend(ipaddress.IPv4Interface(f"{a['local']}/{a['prefixlen']}").network
                        for a in addresses)
        if (len(addresses) != 1 or "LOWER_UP" not in flags or "BROADCAST" not in flags
                or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,14}", name)):
            continue
        item = addresses[0]
        address = item["local"]
        network = ipaddress.IPv4Interface(f"{address}/{item['prefixlen']}").network
        if (item.get("scope") == "global" and network.prefixlen <= 30
                and any(network.subnet_of(block) for block in PRIVATE)
                and address not in (str(network.network_address), str(network.broadcast_address))):
            links.append(Link(name, row["ifindex"], address, network, generation(name)))
    return [link for link in links if sum(net.overlaps(link.network) for net in occupied) == 1]


def available():
    for binary in ("/usr/bin/ip", "/usr/sbin/ip"):
        try:
            data = subprocess.check_output([binary, "-j", "-4", "address", "show", "up"],
                                           timeout=2, stderr=subprocess.DEVNULL)
            return candidates(json.loads(data))
        except FileNotFoundError:
            continue
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
            break
    return []


def listener(link):
    if not hasattr(socket, "SO_BINDTODEVICE") or socket.if_nametoindex(link.name) != link.index:
        raise OSError("Interface unavailable")
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, link.name.encode() + b"\0")
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((link.address, 8443))
        server.setblocking(False)
        return server
    except BaseException:
        server.close()
        raise


async def serve(args, main):
    matches = [link for link in await asyncio.to_thread(available)
               if link.name == args.trusted_interface and link.address == args.trusted_address]
    if len(matches) != 1:
        raise ValueError("Select one active interface with a unique private network")
    args.lan, = matches
    args.bind = args.lan.address
    await main(args)


async def monitor(link, session):
    expires = time.monotonic() + 300
    while link in await asyncio.to_thread(available):
        if session.lan_done or (not session.sender and time.monotonic() >= expires):
            return
        await asyncio.sleep(1)
