"""A small local server that plays Deepgram, for the tests of both streams."""

from contextlib import asynccontextmanager

import httpx
import websockets

from server.deepgram import DeepgramClient


@asynccontextmanager
async def connect_to(pretend_deepgram, monkeypatch, **options):
    """Gives our client. The function we pass in plays the part of Deepgram."""
    async with websockets.serve(pretend_deepgram, "localhost", 0, **options) as server:
        port = next(iter(server.sockets)).getsockname()[1]
        url = f"ws://localhost:{port}/v1"
        monkeypatch.setattr("server.deepgram.DEEPGRAM_SOCKET_URL", url)
        async with httpx.AsyncClient() as http:
            yield DeepgramClient("test-key", http)
