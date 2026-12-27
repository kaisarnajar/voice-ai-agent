import asyncio
from contextlib import asynccontextmanager

import websockets

from server.deepgram import DeepgramClient


@asynccontextmanager
async def connect_to(pretend_deepgram, monkeypatch, **options):
    async with websockets.serve(pretend_deepgram, "localhost", 0, **options) as server:
        port = next(iter(server.sockets)).getsockname()[1]
        url = f"ws://localhost:{port}"
        deepgram = DeepgramClient("test-key")
        monkeypatch.setattr(deepgram, "url", url)
        yield deepgram


async def wait_until(is_true):
    async with asyncio.timeout(1):
        while not is_true():
            await asyncio.sleep(0.005)
