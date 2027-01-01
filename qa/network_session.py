"""Exercise the real native receiver from a second network namespace in CI."""
import asyncio
import base64
import getpass
import json
import socket
import subprocess
import sys

import aiohttp

ADDRESS = "192.168.7.2"
ORIGIN = f"https://{ADDRESS}:8443"


async def phone():
    qr = json.loads(sys.stdin.readline())
    version, ticket, url = subprocess.check_output(
        ["zbarimg", "--quiet", "--raw", "-"], input=base64.b64decode(qr)).decode().strip().splitlines()
    assert version == "PBSCAN1" and url.startswith(ORIGIN + "/#pb1=")
    pin = aiohttp.Fingerprint(bytes.fromhex(url.split("#pb1=")[1]))
    async with aiohttp.ClientSession() as client:
        async with client.ws_connect(ORIGIN + "/ws", origin=ORIGIN, ssl=pin, timeout=aiohttp.ClientWSTimeout(ws_close=1)) as ws:
            await ws.send_str("scan:" + ticket)
            assert (await ws.receive_str(timeout=5)).startswith("compare:")
            assert await ws.receive_str(timeout=5) == "ready"
            await ws.send_str("ping")
            assert await ws.receive_str(timeout=5) == "pong"
            print("paired", flush=True)
            if sys.argv[2] == "loss":
                # Losing the address can strand the close packet. Keep this peer alive
                # until the controller independently observes receiver termination.
                assert sys.stdin.readline() == "stopped\n"


def namespace(name, *args):
    return ["sudo", "-n", "ip", "netns", "exec", name, "sudo", "-u", getpass.getuser(),
            sys.executable, __file__, *args]


def rejected():
    for address in ("192.168.42.10", ADDRESS):
        try:
            probe = socket.create_connection((address, 8443), timeout=1)
        except OSError:
            continue
        probe.close()
        raise AssertionError("Listener accessible from an unselected adapter")


async def test(mode):
    parent, child = socket.socketpair()
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "bridge.py", "--trusted-interface", "wifi0", "--trusted-address",
        ADDRESS, "--desktop-fd", str(child.fileno()), pass_fds=(child.fileno(),))
    child.close()
    reader, writer = await asyncio.open_connection(sock=parent)
    async def event(key):
        while line := await reader.readline():
            state = json.loads(line)
            if state.get(key):
                return state
        raise RuntimeError("Receiver stopped before " + key)
    try:
        pair = await event("qr")
        assert not pair.get("remembered") and not pair.get("code")
        subprocess.run(namespace("pbother", "deny"), check=True)
        peer = await asyncio.create_subprocess_exec(*namespace("pbphone", "phone", mode),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
        peer.stdin.write(json.dumps(pair["qr"]).encode() + b"\n")
        await peer.stdin.drain()
        approval = await event("compare")
        writer.write(b"pair-accept " + approval["ticket"].encode() + b"\n")
        await writer.drain()
        assert await peer.stdout.readline() == b"paired\n"
        if mode == "loss":
            subprocess.run(["sudo", "-n", "ip", "addr", "del", ADDRESS + "/24", "dev", "wifi0"], check=True)
            assert await asyncio.wait_for(proc.wait(), 10) == 0
            peer.stdin.write(b"stopped\n")
            await peer.stdin.drain()
        else:
            assert await asyncio.wait_for(proc.wait(), 10) == 0
        assert await peer.wait() == 0
        print("Private adapter QR, pinned TLS, approval, wrong interface rejection and teardown passed", mode)
    finally:
        writer.close()
        if proc.returncode is None:
            proc.terminate()
            await proc.wait()


async def desktop():
    assert getpass.getuser() != "root"
    def route():
        return subprocess.check_output(["ip", "route", "show", "default"])
    before = route()
    assert b"via 192.168.42.1 dev usb0" in before
    for mode in ("disconnect", "loss"):
        await asyncio.wait_for(test(mode), 30)
        assert route() == before
    print("USB default route unchanged")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        asyncio.run(desktop())
    elif sys.argv[1] == "deny":
        rejected()
    else:
        asyncio.run(phone())
