"""Interactive entry point for the bundled desktop receiver."""
import ipaddress
import multiprocessing
import socket
import sys

import psutil

from bridge import cli


def addresses():
    ranges = [ipaddress.ip_network(cidr) for cidr in
              ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
    return [(name, addr.address) for name, records in psutil.net_if_addrs().items()
            for addr in records if addr.family == socket.AF_INET
            and any(ipaddress.ip_address(addr.address) in block for block in ranges)]


def interactive():
    print("PocketBridge  0.1.0-alpha  |  Android quick start\n")
    print("Enable USB tethering or join a trusted Wi-Fi network.")
    print("Choose this computer's interface. Use only a network you trust.")
    while True:
        choices = addresses()
        for n, (name, ip) in enumerate(choices, 1):
            print(f"  {n}. {name}  {ip}")
        answer = input("Number, Enter to refresh or Q to quit > ").strip()
        if answer.lower() == "q":
            return
        if answer.isdecimal() and 0 < int(answer) <= len(choices):
            break
    ip = choices[int(answer) - 1][1]
    args = ["--bind", ip, "--ephemeral", "--open-dashboard"]
    print("The dashboard works without drivers. Press Enter for preview only.")
    if input("Use an installed virtual webcam? [y/N] ").strip().lower() == "y":
        args.append("--camera")
    if sys.platform.startswith("linux"):
        if input("Create a Pulse-compatible microphone? [y/N] ").strip().lower() == "y":
            args.append("--mic")
    print("Scan the dashboard QR in PocketBridge for Android. Keep this window open.")
    sys.argv[1:] = args
    cli()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if len(sys.argv) > 1:
        cli()
    else:
        try:
            interactive()
        except (EOFError, KeyboardInterrupt):
            pass
        except (Exception, SystemExit) as error:
            print("Could not start PocketBridge.", error)
            input("Press Enter to close.")
            sys.exit(1)
