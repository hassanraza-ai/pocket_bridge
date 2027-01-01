import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import trusted_lan as lan


def row(name="wifi0", local="192.168.7.2", prefix=24):
    return dict(ifname=name, ifindex=9, flags=["UP", "LOWER_UP", "BROADCAST"],
                addr_info=[dict(family="inet", local=local, prefixlen=prefix, scope="global")])


class Trusted(unittest.IsolatedAsyncioTestCase):
    def test_private_hosts_only(self):
        link, = lan.candidates([row(), row("usb0", "10.0.0.2")])[:1]
        self.assertTrue(link.permits("192.168.7.1"))
        for peer in ("192.168.7.0", "192.168.7.255", "192.168.7.2", "192.168.8.8", "::1", None):
            self.assertFalse(link.permits(peer))

    def test_no_public_ambiguous_or_down(self):
        data = row()
        data["flags"].remove("LOWER_UP")
        self.assertFalse(lan.candidates([data]))
        for address, prefix in (("127.0.0.1", 8), ("169.254.9.9", 16), ("192.168.7.4", 8),
                                ("8.8.8.8", 24), ("10.0.0.1", 32), ("172.32.0.1", 24)):
            self.assertFalse(lan.candidates([row(local=address, prefix=prefix)]))
        self.assertFalse(lan.candidates([row(), row("other", "192.168.0.3", 16)]))
        data = row()
        data["addr_info"].extend(row(local="10.2.3.1")["addr_info"])
        self.assertFalse(lan.candidates([data]))

    async def test_expiry_and_stop(self):
        link, = lan.candidates([row()])
        state = SimpleNamespace(lan_done=True, sender=None)
        with patch.object(lan, "available", return_value=[link]), patch.object(lan.asyncio, "sleep") as sleep:
            await lan.monitor(link, state)
            state.lan_done = False
            with patch.object(lan, "time") as clock:
                clock.monotonic.side_effect = (1, 302)
                await lan.monitor(link, state)
            sleep.assert_not_called()
