"""Check real D-Bus serialization using a fake portal on an isolated test bus."""
import asyncio
import os

from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus
from dbus_next.constants import RequestNameReply

from portal_input import DESKTOP, PATH, REMOTE, REQUEST, SESSION, Portal


async def main():
    assert os.environ.get("PB_TEST_BUS") == "private"
    bus = await MessageBus().connect()
    assert await bus.request_name(DESKTOP) == RequestNameReply.PRIMARY_OWNER
    closed = asyncio.Event()
    events = []
    decision = 0

    def respond(msg):
        if msg.message_type != MessageType.METHOD_CALL or msg.path != PATH:
            return
        if msg.interface == "org.freedesktop.DBus.Properties":
            assert msg.body == [REMOTE, "AvailableDeviceTypes"]
            return Message.new_method_return(msg, "v", [Variant("u", 3)])
        assert msg.interface == REMOTE
        if msg.member.startswith("Notify"):
            events.append((msg.member, msg.signature, msg.body[2:]))
            return Message.new_method_return(msg)
        options = msg.body[-1]
        sender = msg.sender[1:].replace(".", "_")
        path = PATH + "/request/" + sender + "/" + options["handle_token"].value
        result = {}
        code = 0
        if msg.member == "CreateSession":
            name = options["session_handle_token"].value
            result["session_handle"] = Variant("s", PATH + "/session/" + sender + "/" + name)
        elif msg.member == "SelectDevices":
            assert options["types"].value == 3 and "persist_mode" not in options
        else:
            assert msg.member == "Start"
            code = decision
            if not code:
                result["devices"] = Variant("u", 3)
        # An immediate response can arrive before the method return.
        bus.send(Message.new_signal(path, REQUEST, "Response", "ua{sv}", [code, result]))
        return Message.new_method_return(msg, "o", [path])

    bus.add_message_handler(respond)
    portal = Portal("remote", closed.set)
    try:
        await portal.open()
        portal.apply(0, 3, -1)
        portal.apply(2, 0, 0)
        portal.type_keys([("Enter", False)])
        await portal.drain()
        assert events == [
            ("NotifyPointerMotion", "oa{sv}dd", [3., -1.]),
            ("NotifyPointerButton", "oa{sv}iu", [272, 1]),
            ("NotifyPointerButton", "oa{sv}iu", [272, 0]),
            ("NotifyKeyboardKeysym", "oa{sv}iu", [0xff0d, 1]),
            ("NotifyKeyboardKeysym", "oa{sv}iu", [0xff0d, 0])]
        await bus.send(Message.new_signal(portal.session, SESSION, "Closed", "a{sv}", [{}]))
        await closed.wait()
        assert portal.closed
        decision = 1
        portal = Portal("remote", closed.set)
        try:
            await portal.open()
        except PermissionError:
            assert portal.task is None
        else:
            raise AssertionError("A declined grant became active")
        print("Private portal bus passed: approval, ordered movement, clicks, typing, revocation, denial")
    finally:
        portal.close()
        bus.disconnect()


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(), 10))
