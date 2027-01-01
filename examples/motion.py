"""Print the active phone's sensor stream as newline-delimited JSON."""
import asyncio
import os

from aiohttp import ClientSession, WSMsgType, WSServerHandshakeError


async def main():
    token = os.getenv("POCKETBRIDGE_MOTION_TOKEN")
    if not token:
        raise SystemExit("Set POCKETBRIDGE_MOTION_TOKEN in both terminals first.")
    async with ClientSession() as client:
        try:
            async with client.ws_connect(
                "http://127.0.0.1:8765/api/v1/motion",
                headers={"Authorization": "Bearer " + token}
            ) as ws:
                async for packet in ws:
                    if packet.type == WSMsgType.TEXT:
                        print(packet.data, flush=True)
        except WSServerHandshakeError as error:
            raise SystemExit({403: "Token rejected", 404: "Motion API disabled",
                              409: "Connect a phone first"}.get(error.status, "Feed unavailable"))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
