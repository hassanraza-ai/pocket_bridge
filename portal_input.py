"""One non-persistent Wayland RemoteDesktop session. No screen or clipboard API."""
import asyncio
import secrets

from remote_input import SPECIAL, MEDIA_SYMBOLS, Strokes


DESKTOP = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
REMOTE = "org.freedesktop.portal.RemoteDesktop"
REQUEST = "org.freedesktop.portal.Request"
SESSION = "org.freedesktop.portal.Session"
MASK = {"touch": 2, "remote": 3, "keys": 1, "slides": 1, "media": 1}
SYMBOLS = dict(zip(SPECIAL, (0xff0d, 0xff08, 0xff09, 0xff1b, 0xff51, 0xff53, 0xff52,
                             0xff54, 0xffff, 0xff50, 0xff57, 0xff55, 0xff56)))
SYMBOLS.update(MEDIA_SYMBOLS)


class Portal(Strokes):
    def __init__(self, mode, disconnected):
        self.mask = MASK[mode]
        self.keyboard = self
        self.disconnected = disconnected
        self.bus = self.owner = self.session = self.task = None
        self.pending = {}
        self.queue = asyncio.Queue(512)
        self.closed = False

    async def call(self, interface, method, signature, body, path=PATH, target=DESKTOP):
        from dbus_next import Message, MessageType
        reply = await self.bus.call(Message(destination=target, path=path, interface=interface,
                                             member=method, signature=signature, body=body))
        if reply.message_type != MessageType.METHOD_RETURN:
            raise RuntimeError("Desktop portal unavailable")
        return reply.body

    def signal(self, msg):
        from dbus_next import MessageType
        if self.closed or msg.message_type != MessageType.SIGNAL:
            return
        if (msg.sender == "org.freedesktop.DBus" and msg.member == "NameOwnerChanged"
                and msg.body[:2] == [DESKTOP, self.owner]):
            self.lost()
        if msg.sender != self.owner:
            return
        if msg.interface == REQUEST and msg.member == "Response":
            future = self.pending.get(msg.path)
            if future and not future.done():
                future.set_result(msg.body)
        if msg.interface == SESSION and msg.path == self.session and msg.member == "Closed":
            self.lost()

    async def request(self, method, signature, args, **options):
        from dbus_next import Variant
        token = "pb" + secrets.token_hex(12)
        sender = self.bus.unique_name[1:].replace(".", "_")
        path = f"{PATH}/request/{sender}/{token}"
        self.pending[path] = future = asyncio.get_running_loop().create_future()
        try:
            options["handle_token"] = Variant("s", token)
            handle, = await self.call(REMOTE, method, signature + "a{sv}", args + [options], target=self.owner)
            if handle != path:
                raise RuntimeError("Unexpected portal request")
            code, result = await future
            if code != 0:
                raise PermissionError("Desktop declined input")
            return result
        finally:
            self.pending.pop(path, None)

    async def open(self):
        from dbus_next import Variant
        from dbus_next.aio import MessageBus
        self.bus = await MessageBus().connect()
        db = "org.freedesktop.DBus"
        def daemon(method, value):
            return self.call(db, method, "s", [value], "/org/freedesktop/DBus", db)
        # Reading a property also activates an installed portal on demand.
        available, = await self.call("org.freedesktop.DBus.Properties", "Get", "ss",
                                    [REMOTE, "AvailableDeviceTypes"])
        if available.value & self.mask != self.mask:
            raise RuntimeError("Missing input devices")
        self.owner, = await daemon("GetNameOwner", DESKTOP)
        self.bus.add_message_handler(self.signal)
        await daemon("AddMatch", f"type='signal',sender='{self.owner}',path_namespace='{PATH}'")
        await daemon("AddMatch", f"type='signal',sender='{db}',member='NameOwnerChanged',arg0='{DESKTOP}'")
        token = "pbs" + secrets.token_hex(12)
        result = await self.request("CreateSession", "", [], session_handle_token=Variant("s", token))
        self.session = result["session_handle"].value
        if not self.session.startswith(PATH + "/session/"):
            raise RuntimeError("Invalid session")
        await self.request("SelectDevices", "o", [self.session], types=Variant("u", self.mask))
        result = await self.request("Start", "os", [self.session, ""])
        if self.closed or result["devices"].value != self.mask:
            raise PermissionError("Desktop did not grant selected devices")
        self.task = asyncio.create_task(self.deliver())
        asyncio.create_task(self.watch_bus())

    async def watch_bus(self):
        try:
            await self.bus.wait_for_disconnect()
        except Exception:
            pass
        self.lost()

    def notify(self, suffix, signature, *args):
        if self.closed:
            raise RuntimeError("Portal closed")
        self.queue.put_nowait(("Notify" + suffix, "oa{sv}" + signature, [self.session, {}, *args]))

    async def deliver(self):
        try:
            while True:
                method, signature, args = await self.queue.get()
                try:
                    await asyncio.wait_for(self.call(REMOTE, method, signature, args, target=self.owner), 2)
                finally:
                    self.queue.task_done()
        except Exception:
            self.lost()

    async def drain(self):
        await asyncio.wait_for(self.queue.join(), 2.5)
        if self.closed:
            raise RuntimeError("Input stopped")

    def apply(self, action, x, y):
        if not self.mask & 2:
            raise ValueError("Pointer not granted")
        if action == 0:
            self.notify("PointerMotion", "dd", float(x), float(y))
        elif action == 1:
            self.notify("PointerAxisDiscrete", "ui", 0, -y)
        elif action in (2, 3, 4, 5):
            button = 273 if action == 3 else 272
            if action != 5:
                self.notify("PointerButton", "iu", button, 1)
            if action != 4:
                self.notify("PointerButton", "iu", button, 0)
        else:
            raise ValueError("Unknown pointer action")

    def resolve(self, name, ctrl):
        if not self.mask & 1:
            raise ValueError("Keyboard not granted")
        return (ord(name) if len(name) == 1 else SYMBOLS[name]), 0xffe3 if ctrl else None

    def event(self, symbol, down):
        self.notify("KeyboardKeysym", "iu", symbol, int(down))

    def flush(self):
        pass

    def lost(self):
        if not self.closed:
            self.close()
            self.disconnected()

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.task:
            self.task.cancel()
        for response in self.pending.values():
            if not response.done():
                response.set_exception(RuntimeError("Session closed"))
        if self.bus:
            # This dedicated connection owns only one session. Disconnecting
            # also cancels a still-visible chooser and revokes every device.
            self.bus.disconnect()
