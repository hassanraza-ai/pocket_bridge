from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop import setup_devices as setup


class Installer(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.loaded = False
        self.names = ["PocketBridge"]
        self.fail = set()

        def run(*args, **kwargs):
            self.calls.append(args)
            return SimpleNamespace(returncode=int(args[0] in self.fail))

        for p in (patch.object(setup, "run", side_effect=run),
                  patch.object(setup, "supported", return_value=True),
                  patch.object(setup, "MODULE"),
                  patch.object(setup, "camera_names", side_effect=lambda: self.names),
                  patch.object(setup.shutil, "which", return_value=None),
                  patch.object(setup.platform, "release", return_value="6.8.0-test"),
                  patch.object(setup.Path, "is_file", return_value=False)):
            p.start()
            self.addCleanup(p.stop)
        setup.MODULE.exists.side_effect = lambda: self.loaded

    def test_packages_and_boot_are_scoped(self):
        self.fail.add("modinfo")
        self.assertEqual(setup.apply("install-boot"), 0)
        self.assertEqual(self.calls[1], ("apt-get", "--no-remove", "--no-install-recommends", "-y",
                         "install", "linux-headers-6.8.0-test", "v4l2loopback-dkms", "pulseaudio-utils"))
        self.assertEqual(self.calls[2], ("modprobe", "--first-time", "v4l2loopback",
                         "devices=1", "card_label=PocketBridge", "exclusive_caps=1"))
        self.assertEqual(self.calls[-1], ("systemctl", "enable", setup.SERVICE))

    def test_no_changes_on_denial(self):
        with patch.object(setup.os, "geteuid", return_value=1000, create=True), \
                patch.object(setup.sys, "argv", ["setup", "install"]):
            self.assertEqual(setup.main(), 10)
        self.assertEqual(setup.apply("other"), 10)
        self.assertFalse(self.calls)

    def test_failures_and_retry(self):
        self.fail = {"apt-get"}
        self.assertEqual(setup.apply("install"), 11)
        self.assertFalse(any(c[0] == "modprobe" for c in self.calls))
        self.fail = {"modprobe"}
        self.assertEqual(setup.apply("install-boot"), 12)
        self.assertFalse(any(c[0] == "systemctl" for c in self.calls))
        self.fail.clear()
        self.assertEqual(setup.apply("install"), 0)
        self.assertNotIn("systemctl", [c[0] for c in self.calls])

    def test_preserve_existing_device_and_disable_only_our_unit(self):
        self.loaded = True
        self.names = ["Other"]
        self.assertEqual(setup.apply("install-boot"), 13)
        self.assertEqual(self.calls, [("apt-get", "--no-remove", "--no-install-recommends",
                                      "-y", "install", "pulseaudio-utils")])
        self.assertEqual(setup.apply("disable-boot"), 0)
        self.assertEqual(self.calls[-1], ("systemctl", "disable", setup.SERVICE))

    def test_safe_kernel_and_no_package_changes_on_repeat(self):
        self.fail.add("modinfo")
        with patch.object(setup.platform, "release", return_value="bad kernel"):
            with self.assertRaises(ValueError):
                setup.apply("install")
        self.loaded = True
        self.calls.clear()
        with patch.object(setup.shutil, "which", return_value="/usr/bin/pacat"):
            self.assertEqual(setup.apply("install"), 0)
        self.assertEqual(self.calls, [])
