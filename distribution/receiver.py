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
    print("PocketBridge 0.5.0-alpha  |  Local device sharing\n")
    if sys.platform.startswith("linux"):
        print("  T. Automatic USB tethering  |  Android internet + peripherals. No debugging.")
    print("  U. Direct USB cable  |  Requires adb and USB debugging on a trusted PC.")
    print("  Or select a USB tether / Wi-Fi address below. No debugging needed.")
    print("Choose this computer's interface. Use only a network you trust.")
    while True:
        choices = addresses()
        for n, (name, ip) in enumerate(choices, 1):
            print(f"  {n}. {name}  {ip}")
        answer = input("Letter, number, Enter to refresh or Q to quit > ").strip()
        if answer.lower() == "q":
            return
        if answer.lower() == "t" and sys.platform.startswith("linux"):
            args = ["--tether", "--system-devices", "--open-dashboard"]
            break
        if answer.lower() == "u":
            args = ["--usb", "--open-dashboard"]
            break
        if answer.isdecimal() and 0 < int(answer) <= len(choices):
            ip = choices[int(answer) - 1][1]
            args = ["--bind", ip, "--ephemeral", "--open-dashboard"]
            break
    if "--system-devices" in args:
        print("System camera and microphone will be offered for the devices selected on Android.")
        sys.argv[1:] = args
        cli()
        return
    print("The dashboard works without drivers. Press Enter for preview only.")
    if sys.platform == "win32":
        from windows_devices import choose
        choose(args)
    elif input("Use an installed virtual webcam? [y/N] ").strip().lower() == "y":
        args.append("--camera")
    if sys.platform.startswith("linux"):
        if input("Create a Pulse-compatible microphone? [y/N] ").strip().lower() == "y":
            args.append("--mic")
    print("Scan the dashboard QR and enter its separate pairing code. Keep this window open.")
    sys.argv[1:] = args
    cli()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if sys.platform == "win32" and sys.argv[1:] == ["--list-devices"]:
        from windows_devices import describe, inventory
        describe(*inventory())
    elif len(sys.argv) > 1:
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
