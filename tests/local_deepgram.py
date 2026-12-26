from contextlib import asynccontextmanager

import websockets

from server.deepgram import DeepgramClient


@asynccontextmanager
async def connect_to(pretend_deepgram, monkeypatch, **options):
    async with websockets.serve(pretend_deepgram, "localhost", 0, **options) as server:
        port = next(iter(server.sockets)).getsockname()[1]
        url = f"ws://localhost:{port}/v1"
        monkeypatch.setattr("server.deepgram.DEEPGRAM_SOCKET_URL", url)
        yield DeepgramClient("test-key")
