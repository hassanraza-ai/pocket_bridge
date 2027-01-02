"""GTK 3 control center for the PocketBridge user session."""
import base64
import os
import queue
import signal
import time
import subprocess
import sys
import threading
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk

sys.path.insert(0, str(Path(__file__).resolve().parent))
from control import (HERE, ROOT, HELPER, LAUNCHER, LOADER, RESULT, STARTUP,
                     CallHealth, Rates, Receiver, check_result, setup, startup)
import setup_devices as driver
sys.path.insert(0, str(ROOT))
import trusted_lan
from linux_av import webcam, microphone


def style(widget, name):
    widget.get_style_context().add_class(name)
    return widget


def box(vertical=True, gap=12):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                   spacing=gap)


def put(parent, widget, expand=False):
    parent.pack_start(widget, expand, expand, 0)
    return widget


def label(parent, text="", css="muted", wrap=False, center=False, expand=False):
    value = Gtk.Label(label=text, xalign=.5 if center else 0, wrap=wrap)
    if wrap:
        value.set_max_width_chars(38)
    if center:
        value.set_justify(Gtk.Justification.CENTER)
    return put(parent, style(value, css), expand)


def button(parent, text, callback, css="secondary"):
    value = put(parent, style(Gtk.Button(label=text, use_underline=True), css))
    value.connect("clicked", lambda _: callback())
    return value


def icon(parent, name, size):
    image = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.DIALOG)
    image.set_pixel_size(size)
    return put(parent, image)


def display(image, data, width, height, fmt):
    loader = GdkPixbuf.PixbufLoader.new_with_type(fmt)
    def scale(obj, w, h):
        ratio = min(width / w, height / h, 1)
        obj.set_size(int(w * ratio), int(h * ratio))
    loader.connect("size-prepared", scale)
    loader.write(base64.b64decode(data))
    loader.close()
    image.set_from_pixbuf(loader.get_pixbuf())


def inspect():
    node, camera_error = webcam()
    audio_error = microphone()
    supported = driver.supported() and HELPER.parent == HERE and HELPER.is_file()
    packages = driver.packages() if supported else []
    return node, camera_error, audio_error, supported, packages, driver.MODULE.exists()


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, receiver):
        super().__init__(application=app, title="PocketBridge")
        self.receiver = receiver
        self.usb_transport = receiver.transport
        self.local_link = None
        self.rates = Rates()
        self.call = CallHealth()
        self.check = self.last_report = None
        self.check_ready = False
        self.phase = self.last_qr = self.profile = None
        self.ready = self.busy = self.closing = False
        self.devices = None
        self.set_default_size(980, 660)
        self.set_icon_name("pocketbridge")
        settings = Gtk.Settings.get_default()
        if "highcontrast" not in settings.get_property("gtk-theme-name").lower():
            css = Gtk.CssProvider()
            css.load_from_path(str(HERE / "panel.css"))
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            style(self, "pb")
        scroll = Gtk.ScrolledWindow()
        self.add(scroll)
        page = box(gap=18)
        page.set_border_width(24)
        scroll.add(page)
        header = put(page, box(False, 12))
        icon(header, "pocketbridge", 40)
        label(header, "PocketBridge", "brand", expand=True)
        self.status = label(header, "Starting", "pill", center=True)
        self.status.set_valign(Gtk.Align.CENTER)
        row = put(page, box(False, 16), True)
        left = put(row, style(box(gap=14), "card"), True)
        left.set_size_request(460, -1)
        self.transport_label = label(left, "ANDROID   /   USB TETHERING", "eyebrow")
        self.title_text = label(left, "Starting receiver", "title")
        self.stack = put(left, Gtk.Stack(), True)
        self.stack.set_homogeneous(False)
        start = style(box(gap=14), "scene")
        self.stack.add_named(start, "waiting")
        steps = put(start, box(gap=14), True)
        steps.set_valign(Gtk.Align.CENTER)
        icon(steps, "phone-symbolic", 56)
        label(steps, "01    Connect a USB data cable", "heading", center=True)
        label(steps, "02    Enable USB tethering on Android", "heading", center=True)
        label(steps, "03    Open PocketBridge on your phone", "heading", center=True)
        label(steps, "Your phone can keep supplying internet.", center=True)
        pair = box(gap=8)
        pair.set_valign(Gtk.Align.CENTER)
        self.stack.add_named(pair, "pair")
        self.qr = put(pair, Gtk.Image())
        self.qr.get_accessible().set_name("Scan this code with PocketBridge on Android")
        self.code = label(pair, "", "code", center=True)
        self.code.set_selectable(True)
        self.pair_tip = label(pair, "", "heading", center=True)
        self.pair_ticket = None
        self.manual_pair = False
        self.switch_pair = button(pair, "Use manual code",
            lambda: self.receiver.pairing("scan" if self.manual_pair else "manual"))
        self.accept_pair = button(pair, "Numbers match · _Approve",
            lambda: self.receiver.pairing("accept", self.pair_ticket))
        self.decline_pair = button(pair, "_Decline",
            lambda: self.receiver.pairing("decline", self.pair_ticket))
        live = style(box(), "scene")
        self.stack.add_named(live, "live")
        self.preview = put(live, Gtk.Image(), True)
        self.preview.get_accessible().set_name("Phone camera preview")
        self.placeholder = label(live, "Camera off", "heading", center=True, expand=True)
        transfer = style(box(), "scene")
        self.stack.add_named(transfer, "parcel")
        self.offer = None
        self.transfer_dialog = None
        self.transfer_label = label(transfer, "", "heading", wrap=True, center=True)
        self.transfer_bar = put(transfer, Gtk.ProgressBar())
        self.file_send = button(transfer, "Send a _file…", lambda: self.transfer_action("file"))
        self.text_send = button(transfer, "Send selected _text…", lambda: self.transfer_action("text"))
        self.receive = button(transfer, "_Accept", lambda: self.transfer_action("accept"), "primary")
        self.decline = button(transfer, "_Decline", lambda: self.transfer_action("decline"))
        self.pause_transfer = button(transfer, "Pause", lambda: self.transfer_action(
            "resume" if self.offer and self.offer["paused"] else "pause"))
        self.copy_received = button(transfer, "Preview received text…", lambda: self.transfer_action("copy"))
        radio = style(box(), "scene")
        self.stack.add_named(radio, "radios")
        self.hotspot = label(radio, "", "heading", center=True)
        self.radio_hint = label(radio, "", wrap=True, center=True)
        self.radio_scan = button(radio, "Scan Bluetooth accessories",
            lambda: self.receiver.radio(self.radio_ticket, "scan"))
        self.radio_list = put(radio, Gtk.ComboBoxText())
        self.radio_read = button(radio, "Read accessory battery",
            lambda: self.receiver.radio(self.radio_ticket, "read:" + (self.radio_list.get_active_id() or "")))
        self.radio_ticket = None
        self.radio_devices = {}
        self.sensors = label(left, "", wrap=True)
        self.sensors.set_no_show_all(True)
        self.sensors.get_accessible().set_name("Shared phone readings")
        self.detail = label(left, "Looking for a USB connection…", wrap=True)
        side = put(row, style(box(gap=11), "card"))
        side.set_size_request(294, -1)
        self.input_kind = self.permission = self.input_state = None
        self.input_sent = None
        self.retry_at = 0
        self.allow_input = button(side, "_Allow input", lambda: self.decide_input(True), "primary")
        self.decline_input = button(side, "Decline control", lambda: self.decide_input(False))
        label(side, "LINUX DEVICES", "eyebrow")
        self.camera = self.device(side, "camera-video-symbolic", "Camera")
        self.audio = self.device(side, "audio-input-microphone-symbolic", "Microphone")
        self.meter = put(side, Gtk.ProgressBar())
        self.meter.get_accessible().set_name("Microphone input level")
        self.drops = label(side, "Waiting for media", wrap=True)
        put(side, Gtk.Separator())
        self.health = label(side, "Checking your devices…", wrap=True, expand=True)
        self.install = button(side, "Set up _devices", self.install_dialog, "primary")
        self.call_button = button(side, "_Test my call", self.test_call)
        self.call_button.set_tooltip_text("Sample both PocketBridge devices in a private browser for five seconds.")
        self.retry = button(side, "_Recheck devices", self.retry_devices)
        self.screen_ticket = None
        self.screen_size = put(side, Gtk.ComboBoxText())
        for mode, name in (("wide", "Landscape · 1280 × 720"), ("compact", "Compact · 960 × 540"),
                           ("portrait", "Portrait · 720 × 1280")):
            self.screen_size.append(mode, name)
        self.screen_size.set_active(0)
        self.extend = button(side, "Create and share _display",
            lambda: self.receiver.approve_screen(self.screen_ticket, self.screen_size.get_active_id()), "primary")
        self.speaker_ticket = None
        self.grant = button(side, "Allow phone _speaker", lambda: self.receiver.approve_speaker(self.speaker_ticket), "primary")
        self.remembered_inputs = []
        self.clear_inputs = button(side, "Forget control approvals", self.receiver.forget_inputs)
        self.stop = button(side, "_Stop sharing", self.receiver.disconnect, "stop")
        self.notice = label(page, "", wrap=True)
        self.notice.set_max_width_chars(95)
        footer = put(page, box(False, 12))
        self.autostart = put(footer, Gtk.CheckButton(label="Open at login"))
        self.autostart.set_active(STARTUP.exists())
        self.autostart.set_sensitive(HERE == HELPER.parent and LAUNCHER.exists())
        self.autostart.connect("toggled", self.change_startup)
        self.network = button(footer, "Trusted _Wi-Fi…", self.choose_network)
        label(footer, "", expand=True)
        self.protect = button(footer, "Protect _pairing", self.confirm_protect)
        self.forget = button(footer, "_Forget phone", self.confirm_forget)
        self.background = put(footer, Gtk.CheckButton(label="Keep running on close"))
        self.background.set_active(True)
        self.background.set_tooltip_text("Close minimizes the connected window. Use Quit to end the connection.")
        button(footer, "_Quit", self.quit)
        self.connect("delete-event", self.close_window)
        self.paused = False
        self.subscriptions = []
        self.watch_session()
        self.connect("destroy", self.unwatch_session)
        self.show_all()
        self.message("")
        self.reset()
        GLib.timeout_add(80, self.tick)
        self.work(inspect, self.checked)

    def watch_session(self):
        # Listen only. Never request a lock, change login settings or block sleep.
        for bus, sender, interface, member in (
            (Gio.BusType.SYSTEM, "org.freedesktop.login1", "org.freedesktop.login1.Manager", "PrepareForSleep"),
            (Gio.BusType.SYSTEM, "org.freedesktop.login1", "org.freedesktop.login1.Session", "Lock"),
            (Gio.BusType.SESSION, "org.freedesktop.ScreenSaver", "org.freedesktop.ScreenSaver", "ActiveChanged"),
            (Gio.BusType.SESSION, "org.gnome.ScreenSaver", "org.gnome.ScreenSaver", "ActiveChanged"),
        ):
            try:
                channel = Gio.bus_get_sync(bus, None)
                sub = channel.signal_subscribe(sender, interface, member, None, None,
                    Gio.DBusSignalFlags.NONE, self.session_event, None)
                self.subscriptions.append((channel, sub))
            except GLib.Error:
                continue

    def unwatch_session(self, *_):
        for channel, subscription in self.subscriptions:
            channel.signal_unsubscribe(subscription)
        self.subscriptions.clear()

    def session_event(self, channel, sender, path, interface, member, parameters, data):
        if self.closing or self.paused:
            return
        if member != "Lock" and parameters.unpack() != (True,):
            return
        # A system lock request on any seat conservatively pauses the receiver.
        self.paused = True
        self.set_network(None)
        self.reset()
        self.show_pause()
        if not self.busy:
            self.receiver.disconnect()
            self.work(self.receiver.shutdown, lambda _: self.show_pause())

    def show_pause(self):
        self.status.set_text("Paused")
        self.title_text.set_text("Sharing paused")
        self.message("Lock or suspend detected. Choose Recheck devices after returning to your desktop.")
        self.controls()

    def device(self, parent, symbol, title):
        title_row = put(parent, box(False, 8))
        icon(title_row, symbol, 22)
        label(title_row, title, "heading")
        return label(parent, "Checking…", wrap=True)

    def message(self, text):
        self.notice.set_text(text)
        self.notice.set_visible(bool(text))

    def reset(self):
        self.ready = False
        self.render({"phase": "waiting", "remembered": False})
        self.controls()

    def decide_input(self, allow):
        if not self.allow_input.get_sensitive() or not self.permission:
            return
        if not self.receiver.approve_input(self.input_kind, self.permission, allow):
            self.message("Could not reach the receiver. Try again or reconnect your phone.")
            return
        self.input_sent = self.permission
        self.retry_at = time.monotonic() + 2
        self.controls()

    def controls(self):
        paired = self.phase in ("standby", "live")
        pending = paired and len(self.permission or "") == 24
        submitting = self.input_sent == self.permission and time.monotonic() < self.retry_at
        self.allow_input.set_visible(pending)
        self.decline_input.set_visible(pending and self.input_state == "pending")
        for action in (self.allow_input, self.decline_input):
            action.set_sensitive(pending and self.ready and not self.busy and not submitting)
        self.extend.set_visible(bool(self.screen_ticket))
        self.screen_size.set_visible(bool(self.screen_ticket))
        self.extend.set_sensitive(self.ready and not self.busy and paired)
        self.grant.set_visible(bool(self.speaker_ticket))
        self.grant.set_sensitive(self.ready and not self.busy and paired)
        self.call_button.set_visible(self.check_ready or self.check is not None)
        self.clear_inputs.set_visible(self.phase == "standby" and bool(self.remembered_inputs))
        self.stop.set_visible(paired)
        self.stop.set_sensitive(self.ready and not self.busy)
        self.stop.set_label("_Disconnect" if self.phase == "standby" else "_Stop and disconnect")
        idle = not self.busy and not paired and not self.pair_ticket
        self.network.set_sensitive(idle and not self.paused)
        self.retry.set_sensitive(idle and not self.local_link)
        self.install.set_sensitive(not self.local_link and bool(self.devices and self.devices[3]) and not paired and not self.busy and not self.paused and not self.pair_ticket)
        self.protect.set_visible(self.remembered and not paired and not self.protected)
        self.protect.set_sensitive(self.ready and not self.busy)
        self.forget.set_sensitive(self.remembered and not self.busy)

    def work(self, job, done):
        self.busy = True
        self.controls()
        def finish(result, error):
            self.busy = False
            if error:
                self.message(error)
                self.controls()
            else:
                done(result)
            return False
        def thread():
            try:
                result = job()
            except (OSError, ValueError, subprocess.SubprocessError, RuntimeError):
                GLib.idle_add(finish, None, "Could not complete this action. Close other receivers and retry.")
            else:
                GLib.idle_add(finish, result, None)
        threading.Thread(target=thread, daemon=True).start()

    def checked(self, info):
        if self.paused:
            self.show_pause()
            return
        self.devices = info
        node, video, audio, supported, packages, loaded = info
        self.camera.set_text(node or "Setup needed")
        self.audio.set_text("Setup needed" if audio else "Ready · 48 kHz")
        problems = [p for p in (video, audio) if p]
        if not supported and problems:
            problems.append("Automatic setup needs the installed Debian or Ubuntu desktop build.")
        self.health.set_text(" ".join(problems) or "Both devices are ready. Start sharing from your phone.")
        self.install.set_label("Set up _devices" if problems else "_Device settings")
        self.controls()
        try:
            self.receiver.start()
        except OSError:
            self.message("Receiver unavailable. Check your installation and retry.")

    def restart(self, action=None):
        self.reset()
        def job():
            self.receiver.shutdown()
            result = action() if action else None
            return result, inspect()
        def done(pair):
            result, info = pair
            if isinstance(result, str):
                self.message(result)
            elif result is not None:
                self.message(RESULT.get(result, "Setup interrupted. Check the package manager and retry.")
                             if result else "Setup finished. Device status refreshed.")
            self.checked(info)
        self.work(job, done)

    def set_network(self, link):
        self.local_link = link
        self.receiver.transport = (("--trusted-interface", link.name, "--trusted-address", link.address)
                                   if link else self.usb_transport)
        self.network.set_label("Return to _USB" if link else "Trusted _Wi-Fi…")
        self.transport_label.set_text(f"LOCAL   /   {link.name}   /   {link.address}" if link
                                      else "ANDROID   /   USB TETHERING")

    def choose_network(self):
        link = None
        if not self.local_link:
            choices = trusted_lan.available()
            if not choices:
                self.message("No available private IPv4 network. Check iproute2, the connection and overlapping subnets.")
                return
            dialog = Gtk.MessageDialog(transient_for=self, modal=True, text="Trust this network for one session?")
            dialog.format_secondary_text(
                "Choose the adapter on your home Wi-Fi or private LAN. Never use a public network. "
                "Anyone on this subnet can reach the pairing service. Compare both numbers before allowing access. "
                "The listener closes on disconnect or after five minutes without pairing.")
            adapters = Gtk.ComboBoxText()
            for option in choices:
                adapters.append_text(f"{option.name}    ·    {option.address}/{option.network.prefixlen}")
            adapters.set_active(0)
            dialog.get_content_area().pack_start(adapters, False, False, 8)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Use once", Gtk.ResponseType.OK)
            dialog.set_default_response(Gtk.ResponseType.CANCEL)
            dialog.show_all()
            answer = dialog.run()
            selected = adapters.get_active()
            dialog.destroy()
            if answer != Gtk.ResponseType.OK or selected < 0:
                return
            link = choices[selected]
        if self.paused or self.busy or self.closing or self.pair_ticket or self.phase not in ("waiting", "pair"):
            return
        self.set_network(link)
        self.message("Scan on the same private network. Pairing is never saved here." if link else "")
        self.restart()

    def retry_devices(self):
        self.paused = False
        self.message("")
        self.restart()

    def change_startup(self, toggle):
        try:
            startup(toggle.get_active())
        except OSError:
            toggle.set_sensitive(False)
            toggle.set_inconsistent(True)
            self.message("Startup file could not be changed. Check your desktop's startup settings.")

    def confirm_protect(self):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, text="Use your login keyring?")
        dialog.format_secondary_text("Move the saved phone credential to Linux Secret Service. Your keyring must be unlocked when reconnecting. Keep a working login keyring until you forget this phone.")
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Protect pairing", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        answer = dialog.run()
        dialog.destroy()
        if answer == Gtk.ResponseType.OK and not self.busy and self.phase in ("waiting", "pair"):
            self.message("Unlock the login keyring if prompted…")
            def protect():
                try:
                    self.receiver.protect()
                    return "Saved pairing protected by your login keyring."
                except (OSError, subprocess.SubprocessError):
                    return "Could not verify the login keyring. Check Secret Service and libsecret-tools."
            self.restart(protect)

    def confirm_forget(self):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, text="Forget this phone?")
        dialog.format_secondary_text("This ends sharing and removes the saved pairing here. Also choose Forget trusted PC on Android.")
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Forget phone", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        answer = dialog.run()
        dialog.destroy()
        if answer == Gtk.ResponseType.OK and not self.busy:
            self.message("Removing the saved pairing…")
            def forget():
                try:
                    self.receiver.forget()
                    return "Saved pairing removed from this PC."
                except (OSError, subprocess.SubprocessError):
                    return "Could not remove pairing. Unlock your keyring and retry."
            self.restart(forget)

    def install_dialog(self):
        node, video, audio, supported, packages, loaded = self.devices
        if not supported or self.busy:
            return
        dialog = Gtk.Dialog(title="Linux device setup", transient_for=self, modal=True)
        content = dialog.get_content_area()
        content.set_border_width(22)
        content.set_spacing(14)
        label(content, "Prepare your call devices", "title")
        plan = []
        if packages:
            plan.append("Install missing packages and their dependencies from your configured repositories.")
            plan.extend("•  " + package for package in packages)
        if not loaded:
            plan.append("Load v4l2loopback to create a dedicated PocketBridge camera.")
        elif not node:
            plan.append("A loopback driver is already loaded. Existing cameras will be left alone.")
        else:
            plan.append("Keep the existing PocketBridge camera.")
        plan.append("Use the current audio service. Your desktop will ask for administrator approval. Secure Boot may require driver signing.")
        explanation = label(content, "\n\n".join(plan), wrap=True)
        explanation.set_max_width_chars(52)
        boot = put(content, Gtk.CheckButton(label="Prepare the camera on future boots"))
        boot.set_active(LOADER.is_symlink())
        boot.set_sensitive(not loaded or bool(node))
        if LOADER.is_symlink():
            dialog.add_button("Disable at boot", 7)
            boot.set_sensitive(False)
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Apply setup", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        dialog.show_all()
        answer = dialog.run()
        persist = boot.get_active()
        dialog.destroy()
        if answer not in (7, Gtk.ResponseType.OK):
            self.message("Setup cancelled. Your configuration is unchanged.")
            return
        if self.phase in ("standby", "live") or self.busy or self.paused:
            self.message("Disconnect the phone before applying setup.")
            return
        action = "disable-boot" if answer == 7 else "install-boot" if persist else "install"
        self.message("Waiting for approval and preparing devices. The driver build may take several minutes.")
        self.restart(lambda: setup(action))

    def test_call(self):
        if self.check:
            self.cancel_check()
            self.message("Call test cancelled.")
            return
        if not self.check_ready:
            return
        python = Path.home() / ".local/share/pocketbridge/call-check/bin/python3"
        script = HERE / "check_call.py"
        if not script.exists():
            script = ROOT / "qa/check_call.py"
        try:
            self.check = subprocess.Popen(
                [str(python) if python.is_file() else sys.executable, "-I", str(script),
                 "--test-camera-and-mic", "--desktop"], start_new_session=True,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            self.message("Cannot start the browser test. See DESKTOP.md.")
            return
        self.check_until = time.monotonic() + 30
        self.call_button.set_label("Cancel test")
        self.message("Testing both devices locally. Move and speak for five seconds. Nothing is recorded.")

    def cancel_check(self):
        if self.check:
            child, self.check = self.check, None
            if child.poll() is None:
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                threading.Thread(target=child.wait, daemon=True).start()
            child.stdout.close()
            self.call_button.set_label("_Test my call")
            self.message("")

    def tick(self):
        if self.closing:
            return False
        child = self.receiver.child
        if self.busy or child is None:
            return True
        if child.poll() is not None:
            local = self.local_link
            self.set_network(None)
            self.receiver.shutdown()
            self.reset()
            self.remembered = (Path.home() / ".config/pocketbridge/tether.key").is_file()
            self.controls()
            self.status.set_text("Offline")
            if local:
                self.title_text.set_text("Local session ended")
                self.message("Choose Trusted Wi-Fi again or Recheck devices for USB. Check your adapter, firewall and port 8443 if pairing failed.")
                return True
            self.title_text.set_text("Receiver stopped")
            self.message("Check for another receiver, port 8443, pairing file permissions or a locked keyring. Choose Recheck devices to restart.")
            return True
        try:
            while True:
                event = self.receiver.messages.get_nowait()
                self.ready = True
                self.render(event)
        except queue.Empty:
            pass
        if self.phase == "live" and self.last_report and time.monotonic() - self.last_report > 3:
            self.check_ready = False
            self.cancel_check()
            self.controls()
            self.health.set_text("Receiver updates stopped. Check the connection and reconnect.")
        if self.check:
            if self.check.poll() is not None:
                result = check_result(self.check.stdout.read(8192))
                self.cancel_check()
                self.message(result)
            elif time.monotonic() > self.check_until:
                self.cancel_check()
                self.message("Browser test timed out. Check your browser installation.")
        return True

    def transfer_action(self, action):
        if not self.offer or self.transfer_dialog:
            return
        offer = self.offer
        ticket = offer["ticket"]
        item = offer["item"]
        value = ""
        dialog = None
        if action in ("file", "accept") and (action == "file" or item["kind"] == "file"):
            send = action == "file"
            dialog = Gtk.FileChooserDialog(title="Select file for this phone" if send else "Choose a new file",
                transient_for=self, modal=True, action=Gtk.FileChooserAction.OPEN if send else Gtk.FileChooserAction.SAVE)
            dialog.set_local_only(True)
            if not send:
                dialog.set_current_name(item["name"])
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Review" if send else "Accept and save", Gtk.ResponseType.OK)
        elif action in ("text", "copy"):
            outgoing = action == "text"
            dialog = Gtk.Dialog(title="Text for this phone" if outgoing else "Text from phone",
                                transient_for=self, modal=True)
            dialog.set_default_size(430, 240)
            view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, editable=outgoing)
            view.get_buffer().set_text("" if outgoing else offer["text"])
            scroll = Gtk.ScrolledWindow()
            scroll.add(view)
            dialog.get_content_area().pack_start(scroll, True, True, 8)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Send to phone" if outgoing else "Copy to clipboard", Gtk.ResponseType.OK)
        if dialog:
            self.transfer_dialog = dialog
            try:
                dialog.show_all()
                if dialog.run() != Gtk.ResponseType.OK or not self.same_offer(offer):
                    return
                if action in ("file", "accept"):
                    value = dialog.get_filename()
                    if not value or len(os.fsencode(value)) > 4096:
                        self.message("Choose a local path.")
                        return
                    if action == "accept" and os.path.lexists(value):
                        self.message("That name already exists. Choose another name.")
                        return
                else:
                    buf = view.get_buffer()
                    value = buf.get_text(*buf.get_bounds(), True)
                    if action == "copy":
                        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(value, -1)
                        self.message("Copied the selected text. Clipboard history may retain it.")
                        return
                    if not 0 < len(value.encode()) <= 4096:
                        self.message("Choose between 1 and 4096 bytes of UTF-8 text.")
                        return
            finally:
                dialog.destroy()
                self.transfer_dialog = None
        if action == "file":
            try:
                size = os.stat(value, follow_symlinks=False).st_size
            except OSError:
                self.message("File unavailable. Check permissions and try again.")
                return
            if not os.path.isfile(value) or os.path.islink(value) or size > 32 * 1024 * 1024:
                self.message("Choose a regular file up to 32 MiB.")
                return
            dialog = Gtk.MessageDialog(transient_for=self, modal=True, text="Send to the paired phone?")
            dialog.format_secondary_text(f"{Path(value).name} · {size:,} bytes")
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Send offer", Gtk.ResponseType.OK)
            self.transfer_dialog = dialog
            try:
                if dialog.run() != Gtk.ResponseType.OK or not self.same_offer(offer):
                    return
            finally:
                dialog.destroy()
                self.transfer_dialog = None
        self.receiver.parcel(ticket, action, value)

    def same_offer(self, previous):
        return (self.offer is not None and self.offer["ticket"] == previous["ticket"]
                and self.offer["phase"] == previous["phase"])

    def render_transfer(self, offer):
        self.stack.set_visible_child_name("parcel")
        self.title_text.set_text("Files and text")
        self.detail.set_text("No automatic clipboard access. Stop sharing to cancel and clear this session.")
        self.health.set_text("One transfer at a time. Start a fresh session to send another item.")
        self.camera.set_text("Off")
        self.audio.set_text("Off")
        phase, item = offer["phase"], offer["item"]
        label_text = {
            "idle": "Send one item or wait for your phone",
            "review": "Accept from phone?",
            "offered": "Waiting for the phone to accept",
            "receiving": "Receiving from phone",
            "sending": "Sending to phone",
            "verifying": "Checking the received data…",
            "done": "Transfer verified",
            "declined": "Transfer declined",
        }.get(phase, "Stopped")
        if item:
            label_text += f"\n{item['name']} · {item['size']:,} bytes"
        self.transfer_label.set_text(label_text)
        active = phase in ("receiving", "sending")
        self.transfer_bar.set_visible(active)
        if active:
            self.transfer_bar.set_fraction(offer["offset"] / max(1, item["size"]))
        self.file_send.set_visible(phase == "idle")
        self.text_send.set_visible(phase == "idle")
        self.receive.set_visible(phase == "review")
        self.decline.set_visible(phase == "review")
        self.pause_transfer.set_visible(active)
        self.pause_transfer.set_label("Resume" if offer["paused"] else "Pause")
        self.copy_received.set_visible(bool(offer["text"]))
        if phase == "review":
            self.receive.set_label("Choose destination…" if item["kind"] == "file" else "Accept text for preview")

    def render_radios(self, data):
        self.stack.set_visible_child_name("radios")
        self.title_text.set_text("Phone radios")
        self.detail.set_text("Android handles the Bluetooth connection. Approve each request on the phone.")
        self.health.set_text("Radio controls do not change the internet route.")
        state = data["hotspot"]
        if state == "unknown":
            state = {
                "legacy": "Unknown · Live status needs Android 16 or newer",
                "unavailable": "Unknown · Android could not start reporting",
                "listening": "Waiting for Android"
            }.get(data.get("reporting"), "Unknown · Check phone settings")
        self.hotspot.set_text("Phone Wi-Fi hotspot · " + state)
        self.radio_ticket = data["ticket"]
        if self.radio_devices != data["devices"]:
            self.radio_devices = data["devices"]
            self.radio_list.remove_all()
            for number, (key, name) in enumerate(self.radio_devices.items(), 1):
                self.radio_list.append(key, f"{number} · {name}")
            if self.radio_devices:
                self.radio_list.set_active(0)
        mode = data["state"]
        available = mode not in ("confirm", "scanning", "reading", "unsupported")
        self.radio_scan.set_sensitive(available)
        self.radio_read.set_sensitive(available and bool(self.radio_devices))
        self.radio_list.set_sensitive(available and bool(self.radio_devices))
        name = self.radio_devices.get(data["selection"], "Accessory")
        self.radio_hint.set_text({
            "ready": "Find nearby Bluetooth Low Energy accessories using your phone.",
            "confirm": "Check your phone to approve this request.",
            "scanning": "Scanning for up to 10 seconds…",
            "done": "Choose a device below." if self.radio_devices else "No accessories found. Try again nearby.",
            "reading": "Looking for a readable battery service…",
            "battery": f"{name} · {data['battery']}% battery",
            "unsupported": "Bluetooth discovery requires Android 12 or newer and BLE support.",
            "denied": "Request declined or Nearby devices permission missing.",
            "expired": "Request expired. Try again.",
            "off": "Turn on Bluetooth on the phone and retry.",
            "missing": "This accessory has no readable standard battery service."
        }.get(mode, "Bluetooth unavailable. Check permissions, move closer and rescan."))

    def render(self, event):
        phase = event["phase"]
        changed = phase != self.phase
        previous = self.phase
        self.phase = phase
        self.pair_ticket = event.get("ticket") if phase == "pair" else None
        self.accept_pair.set_visible(bool(self.pair_ticket))
        self.decline_pair.set_visible(bool(self.pair_ticket))
        self.switch_pair.set_visible(not self.local_link and not self.pair_ticket)
        previous_offer = self.offer
        self.offer = event.get("parcel")
        if previous_offer and not self.same_offer(previous_offer):
            if self.transfer_dialog:
                self.transfer_dialog.response(Gtk.ResponseType.CANCEL)
            self.transfer_label.set_text("")
        self.screen_ticket = event.get("screenTicket")
        if event.get("displayWarning") and changed:
            self.message("Could not verify monitor cleanup. Check outputs in Sway before reconnecting.")
        self.speaker_ticket = event.get("speakerTicket")
        self.remembered_inputs = event.get("allowedInputs", [])
        if (event.get("inputState") == "pending" and event.get("permission") != self.permission
                and self.get_window() and self.get_window().get_state() & Gdk.WindowState.ICONIFIED):
            self.present()
        self.input_kind, self.permission = event.get("input"), event.get("permission")
        self.input_state = event.get("inputState")
        self.remembered = event["remembered"]
        self.protected = event.get("protected", False)
        self.rates.update(event)
        self.last_report = time.monotonic()
        conditions = self.devices[1:3] if self.devices else (None, None)
        diagnosis = self.call.update(event, conditions)
        self.check_ready = (phase == "live" and not event.get("speaker") and not event["failed"]
                            and all(event["delivered"].values())
                            and all(event["at"] - event["arrivals"].get(k, -10) < 2 for k in self.call.kinds))
        if not self.check_ready:
            self.cancel_check()
        lines = event.get("readings", [])
        self.sensors.set_text("\n".join(lines))
        self.sensors.set_visible(bool(lines))
        if self.radio_ticket and not event.get("radios"):
            self.radio_ticket = None
            self.radio_devices = {}
            self.radio_list.remove_all()
            self.radio_hint.set_text("")
            self.hotspot.set_text("")
        if changed:
            self.last_qr = self.profile = None
            self.qr.clear()
            self.code.set_text("")
            self.preview.clear()
            self.preview.hide()
            self.placeholder.show()
            self.meter.set_fraction(0)
            self.stack.set_visible_child_name("live" if phase == "standby" else phase)
            self.status.set_text({"waiting": "USB disconnected", "pair": "Local network" if self.local_link else "USB connected",
                                  "standby": "Connected · Idle", "live": "Sharing"}[phase])
            self.title_text.set_text({"waiting": "Connect your phone", "pair": "Scan to pair",
                                      "standby": "Phone connected", "live": "Live preview"}[phase])
            self.placeholder.set_text("Connected · No devices active" if phase == "standby" else "Camera off")
            self.drops.set_text("Waiting for media")
            if self.devices:
                node, video, audio = self.devices[:3]
                self.camera.set_text(node or "Setup needed")
                self.audio.set_text("Setup needed" if audio else "Ready · 48 kHz")
            if self.devices and any(conditions):
                self.health.set_text(" ".join(filter(None, conditions)))
            elif self.devices:
                self.health.set_text("The preview is reduced to save CPU. Camera fps measures frames sent to Linux."
                                     if phase == "live" else "Both devices are ready. Start sharing from your phone.")
            if phase == "live":
                style(self.status, "active")
            else:
                self.status.get_style_context().remove_class("active")
            if previous == "live" or phase == "live":
                app = self.get_application()
                if app and app.get_dbus_connection():
                    app.send_notification("sharing", Gio.Notification.new(
                        "Phone sharing started" if phase == "live" else "Phone sharing stopped"))
        self.controls()
        if phase == "waiting":
            self.detail.set_text("Waiting for the USB network. No USB debugging needed.")
        elif phase == "pair":
            code = event.get("code")
            self.manual_pair = bool(code)
            self.qr.set_visible(not self.pair_ticket)
            self.code.set_visible(bool(code or self.pair_ticket))
            if self.pair_ticket:
                self.qr.clear()
                self.last_qr = None
                self.code.set_text(event["compare"])
                self.pair_tip.set_text("Compare this number with your phone.")
                self.title_text.set_text("Remember this phone?" if event["saving"] else "Pair this phone?")
                self.detail.set_text("Approve only if both screens match. This request expires in 30 seconds.")
                return
            self.title_text.set_text("Manual pairing" if code else "Scan to pair")
            self.switch_pair.set_label("Use one scan" if code else "Use manual code")
            if self.last_qr != event["qr"]:
                display(self.qr, event["qr"], 280, 280, "png")
                self.last_qr = event["qr"]
            self.code.set_text(" ".join(code[i:i+4] for i in range(0, 16, 4)) if code else "")
            self.pair_tip.set_text("Enter all four groups on your phone." if code else "No code to type")
            self.detail.set_text({
                "conflict": "Two phones tried to pair. Scan again with one phone.",
                "expired": "Approval timed out. Scan the new QR.",
                "declined": "Pairing declined. Scan again when ready.",
                "cancelled": "Pairing stopped. Scan the new QR."
            }.get(event.get("issue"), "Incorrect code. Check all four groups." if code and event["rejected"]
                  else "Scan the QR and enter the code on the phone." if code
                  else "Scan in PocketBridge, choose devices and tap Start sharing."))
        elif self.offer:
            self.render_transfer(self.offer)
        elif event.get("screen"):
            mode = event["screen"]
            self.title_text.set_text("Extended display")
            self.status.set_text("Display active" if mode == "active" else "Display request")
            self.camera.set_text("Off")
            self.audio.set_text("Off")
            self.placeholder.set_text({
                "requested": "Add a monitor to the right?",
                "starting": "Creating an empty desktop…",
                "active": event.get("monitor") or "Second monitor"
            }.get(mode, "Display stopped"))
            self.detail.set_text("Everything on the new monitor will be visible on your phone. "
                                 "Stop sharing to decline or remove it.")
            self.health.set_text("Choose a size and approve within 45 seconds. No mouse or keyboard control."
                                 if mode == "requested" else
                                 "Move a window to the added workspace. Keep the current monitor layout."
                                 if mode == "active" else "Checking the Sway output and capture service…")
            if mode == "active":
                width, height = event["geometry"]
                self.drops.set_text(f"{width} × {height} · {event['frames']} frames sent")
            else:
                self.drops.set_text("View only")
        elif event.get("radios"):
            self.render_radios(event["radios"])
        elif event.get("speaker"):
            mode = event["speaker"]
            self.title_text.set_text("Phone speaker")
            self.camera.set_text("Off during playback")
            self.audio.set_text("Off during playback")
            self.placeholder.set_text({
                "requested": "Allow audio on this PC?",
                "starting": "Preparing audio output…",
                "active": "PocketBridge Phone",
            }.get(mode, "Audio output unavailable"))
            self.status.set_text("Playback" if mode == "active" else "Speaker request")
            self.drops.set_text(f"{event['played']} blocks sent · {event['skipped']} skipped")
            self.health.set_text("Only audio routed to PocketBridge Phone is sent. Stop sharing to remove the output.")
            self.detail.set_text({
                "requested": "Allow this session to create a Linux playback device, or stop sharing to decline.",
                "starting": "Checking the audio server…",
                "active": "Route your app to PocketBridge Phone, then tap Enable sound on Android.",
            }.get(mode, "Check your audio service and default output. Stop and retry."))
        elif phase == "standby":
            self.detail.set_text("Choose another tool on your phone. Disconnects after 30 minutes idle.")
            names = {"game": "gamepad", "tablet": "drawing tablet", "touch": "touchpad",
                     "remote": "mouse and keyboard", "keys": "keyboard", "slides": "slides", "media": "media"}
            self.health.set_text("Allowed until disconnect · " + ", ".join(names[k] for k in self.remembered_inputs)
                                 if self.remembered_inputs else "No control permissions saved.")
        else:
            self.health.set_text(diagnosis)
            if "jpeg" in event:
                display(self.preview, event["jpeg"], 448, 260, "jpeg")
                if event.get("size"):
                    w, h = event["size"]
                    self.title_text.set_text(f"Live preview · {w} × {h}")
                self.preview.show()
                self.placeholder.hide()
            if event.get("document"):
                self.title_text.set_text("Document · Frozen" if event["document"] == "frozen" else "Document · Live")
            level = min(1.0, event["peak"] ** .5)
            self.meter.set_fraction(max(level, self.meter.get_fraction() * .65))
            if self.call.active == {"audio"} and not self.input_kind:
                self.title_text.set_text("Microphone only")
                live = event["at"] - event["arrivals"].get("audio", -10) < 2
                self.placeholder.set_text("Receiving audio" if live else "Waiting for audio")
                self.camera.set_text("Off this session")
            for name, widget, rate, units in (("video", self.camera, self.rates.camera, "fps"),
                                              ("audio", self.audio, self.rates.mic, "blocks/s")):
                if name in event["failed"]:
                    widget.set_text("Output failed · Reconnect to retry")
                elif event["delivered"][name]:
                    widget.set_text("Starting…" if rate is None else f"{rate:.1f} {units}")
            drops = event["drops"]
            self.drops.set_text(f"Skipped   {drops['video']} frames · {drops['audio']} audio blocks")
            self.detail.set_text("Select the shared PocketBridge devices in your call app."
                                 if self.call.active else "Choose camera or microphone on your phone to check a call.")

        if lines and not self.preview.get_visible() and not self.input_kind:
            self.title_text.set_text("Phone readings")
            self.placeholder.set_text("Sensors active")
            self.detail.set_text("Stale readings need a new sample. Stop individual sensors on your phone.")
        elif not lines and self.placeholder.get_text() == "Sensors active":
            self.placeholder.set_text("Camera off")
            self.title_text.set_text("Live preview")
        if self.input_kind:
            name = {"touch": "touchpad", "game": "gamepad", "tablet": "drawing tablet",
                    "keys": "keyboard", "remote": "mouse and keyboard", "slides": "slide controls",
                    "media": "media controls"}[self.input_kind]
            self.allow_input.set_label("Allow " + name)
            portal = event.get("portal", False)
            setup = event.get("setupController", False)
            if self.permission == "active":
                self.status.set_text("Input enabled")
                self.detail.set_text("Controls follow focus. Keep your slide show focused. Disconnect to revoke."
                                     if self.input_kind == "slides" else
                                     f"Phone {name} enabled. Approved until disconnect.")
            elif self.input_state == "opening":
                self.status.set_text("Enabling input")
                self.detail.set_text("Confirm the Linux system dialog to enable control for this session."
                                     if portal or setup else "Opening your input device…")
            elif self.input_state in ("declined", "unavailable", "expired", "revoked"):
                title, reason = {
                    "declined": ("Input declined", "Your phone has no control."),
                    "expired": ("Approval expired", "The 45-second approval window ended."),
                    "revoked": ("Control stopped", "The system closed the input session."),
                    "unavailable": ("Input unavailable",
                                    "Check that your desktop supports the Remote Desktop portal and it is running."
                                    if portal else "Check the Linux authorization agent and uinput module."
                                    if setup else "Check X11 access or Linux input device permissions."),
                }[self.input_state]
                self.status.set_text(title)
                self.detail.set_text(reason + " Restart sharing on the phone to retry.")
            else:
                self.status.set_text("Allow until disconnect?")
                if self.input_kind == "slides":
                    self.detail.set_text("Allow Page Down, Page Up, B and Escape in the focused app? "
                                         "Focus the slide show before using the remote.")
                elif self.input_kind == "media":
                    self.detail.set_text("Allow only play/pause, previous, next and stop media keys?")
                elif self.input_kind in ("remote", "keys"):
                    self.detail.set_text("This phone can type, use shortcuts and submit commands in any focused app. "
                                         "Approve only your own phone. Stop sharing to decline.")
                else:
                    self.detail.set_text(f"Allow this phone to use the {name} until you disconnect? " +
                                         ("Linux will ask for administrator approval to create just this device."
                                          if setup else "This affects the whole desktop."))
            if not self.preview.get_visible():
                self.title_text.set_text(name.capitalize())
                self.placeholder.set_text("Paired · Choose Allow or Decline" if self.input_state == "pending"
                                          else self.status.get_text())

    def close_window(self, *_):
        if self.background.get_active() and self.phase in ("live", "standby") and not self.closing:
            self.iconify()
            app = self.get_application()
            if app and app.get_dbus_connection():
                alert = Gio.Notification.new("PocketBridge is still connected")
                alert.set_body("Open PocketBridge to manage sharing or quit.")
                alert.set_default_action("app.open")
                alert.add_button("Disconnect", "app.disconnect")
                app.send_notification("sharing", alert)
            return True
        return self.quit()

    def quit(self, *_):
        if self.busy:
            self.message("Wait for device setup to finish or cancel the authorization prompt.")
            return True
        if not self.closing:
            self.cancel_check()
            self.closing = True
            self.hide()
            def finish():
                self.receiver.shutdown()
                GLib.idle_add(self.destroy)
            threading.Thread(target=finish, daemon=True).start()
        return True


def main():
    if os.geteuid() == 0:
        raise SystemExit("Run the desktop as a regular user.")
    GLib.set_prgname("PocketBridge")
    GLib.set_application_name("PocketBridge")
    app = Gtk.Application(application_id="ai.hassanraza.PocketBridge")
    def activate(application):
        if application.get_windows():
            application.get_windows()[0].present()
        else:
            Window(application, Receiver([str(ROOT / "PocketBridge")])).present()
    for name in ("open", "disconnect"):
        action = Gio.SimpleAction.new(name, None)
        def handle(action, _parameter):
            window = app.get_active_window()
            if action.get_name() == "open":
                activate(app)
            elif window:
                window.receiver.disconnect()
        action.connect("activate", handle)
        app.add_action(action)
    app.connect("activate", activate)
    return app.run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
