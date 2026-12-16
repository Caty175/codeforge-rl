import asyncio
import gc
import sys
import unittest
from collections import Counter

# HTTPX provides the mock transport. Exit 2 signals a missing test dependency
# so the runner can distinguish setup problems from a failed assertion.
try:
    import httpx
except ImportError:
    sys.exit(2)

# Local validation copies the candidate beside this file. Docker puts it in
# /app and adds /app to PYTHONPATH. Keep this import independent of the solution.
from gateway import Gateway


class Contract(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.calls = Counter()
        self.release = asyncio.Event()
        self.mode = "ok"
        self.url = "https://example.test/item?q=7"

        async def handle(request):
            key = (request.method, str(request.url), request.headers["authorization"])
            self.calls[key] += 1
            await self.release.wait()
            if self.mode == "offline":
                raise httpx.ConnectError("offline", request=request)
            return httpx.Response(503 if self.mode == "busy" else 200,
                                  content=" ".join(key).encode())

        self.client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        self.addAsyncCleanup(self.client.aclose)
        self.gateway = Gateway(self.client)

    async def start_group(self, pairs):
        tasks = [asyncio.create_task(self.gateway.get(*pair)) for pair in pairs]
        for _ in range(100):
            await asyncio.sleep(0)
        return tasks

    async def test_concurrent_and_fresh(self):
        pair = (self.url, "alice")
        tasks = await self.start_group([pair] * 19)
        self.release.set()
        expected = f"GET {self.url} Bearer alice".encode()
        self.assertEqual(await asyncio.gather(*tasks), [expected] * 19)
        self.assertEqual(self.calls.total(), 1)
        self.assertEqual(await self.gateway.get(*pair), expected)
        self.assertEqual(self.calls.total(), 2)

    async def test_independent_keys(self):
        pairs = [(self.url + suffix, token) for suffix in ("", "&page=2")
                 for token in ("alice", "bob")]
        tasks = await self.start_group(pairs * 2)
        started = self.calls.copy()
        self.release.set()
        self.assertEqual(await asyncio.gather(*tasks),
                         [f"GET {u} Bearer {t}".encode() for u, t in pairs * 2])
        self.assertEqual(len(started), 4)
        self.assertEqual(self.calls.total(), 4)

    async def test_cancel(self):
        tasks = await self.start_group([(self.url, "a")] * 3)
        for task in tasks[:2]:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.release.set()
        self.assertTrue(await tasks[-1])
        self.assertEqual(self.calls.total(), 1)

    async def test_retry(self):
        for mode, error in [("offline", httpx.ConnectError), ("busy", httpx.HTTPStatusError)]:
            self.calls.clear()
            self.release.clear()
            self.mode = mode
            tasks = await self.start_group([(self.url, "b")] * 4)
            self.release.set()
            for task in tasks:
                with self.assertRaises(error):
                    await task
            self.mode = "ok"
            self.assertTrue(await self.gateway.get(self.url, "b"))
            self.assertEqual(self.calls.total(), 2)

    async def test_abandoned(self):
        loop = asyncio.get_running_loop()
        errors = []
        loop.set_exception_handler(lambda _, ctx: errors.append(ctx))
        self.mode = "offline"
        task, = await self.start_group([(self.url, "a")])
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.release.set()
        for _ in range(20):
            await asyncio.sleep(0)
        gc.collect()
        self.assertFalse(errors)
        self.mode = "ok"
        self.assertTrue(await self.gateway.get(self.url, "a"))
        self.assertEqual(self.calls.total(), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
