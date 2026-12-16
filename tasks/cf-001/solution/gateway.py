import asyncio


class Gateway:
    def __init__(self, client):
        self.client = client
        self.pending = {}

    async def _fetch(self, url, token):
        response = await self.client.get(url, headers={"Authorization": f"Bearer {token}"})
        response.raise_for_status()
        return response.content

    def _finished(self, key, task):
        if self.pending.get(key) is task:
            del self.pending[key]
        if not task.cancelled():
            task.exception()  # Observe failures even after the last waiter leaves.

    async def get(self, url: str, token: str) -> bytes:
        key = (url, token)
        task = self.pending.get(key)
        # No yield between lookup and registration on this event loop.
        if task is None or task.done():
            task = asyncio.create_task(self._fetch(url, token))
            self.pending[key] = task
            task.add_done_callback(lambda done: self._finished(key, done))
        await asyncio.wait({task})
        return task.result()

