"""Public adapter for concurrent gateway observations."""
import asyncio
import httpx
import json
import sys

source, (url, a, b) = json.load(sys.stdin)
namespace = {"__name__": "gateway"}
exec(source, namespace)


async def main():
    calls = []
    event = asyncio.Event()
    mode = "ok"

    async def transport(request):
        text = str(request.url) + " " + request.headers.get("authorization", "")
        calls.append(text)
        await event.wait()
        if mode == "offline":
            raise httpx.ConnectError("offline", request=request)
        return httpx.Response(503 if mode == "busy" else 200, content=text.encode())

    async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as client:
        gateway = namespace["Gateway"](client)

        async def get(u, t):
            try:
                return (await gateway.get(u, t)).decode()
            except (Exception, asyncio.CancelledError) as exc:
                return type(exc).__name__

        tasks = [asyncio.create_task(get(u,t)) for u,t in [(url,a),(url,a),(url,b),(url+"2",a)]]
        for _ in range(100):
            await asyncio.sleep(0)
        initial = sorted(calls)
        tasks[0].cancel()
        await asyncio.sleep(0)
        event.set()
        values = [initial, await asyncio.gather(*tasks)]
        for mode in ("ok", "busy", "offline", "ok"):
            values.append(await get(url, a))
        return values + [len(calls)]


print(json.dumps(asyncio.run(main())))
