class Gateway:
    def __init__(self, client):
        self.client = client

    async def get(self, url: str, token: str) -> bytes:
        response = await self.client.get(url, headers={"Authorization": f"Bearer {token}"})
        response.raise_for_status()
        return response.content
