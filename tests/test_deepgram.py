"""Tests for the connection to Deepgram. A small local server plays Deepgram."""

import asyncio

import pytest

from server.deepgram import DeepgramClient, create_http_client


@pytest.mark.asyncio
async def test_an_old_unused_connection_is_not_used_again(monkeypatch):
    connections = []

    async def pretend_deepgram(reader, writer):
        connections.append(writer)
        while await reader.readline():  # one round for each request
            await reader.readuntil(b"\r\n\r\n")
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n")
        writer.close()

    async with await asyncio.start_server(pretend_deepgram, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        monkeypatch.setattr("server.deepgram.DEEPGRAM_URL", f"http://127.0.0.1:{port}")
        monkeypatch.setattr("server.deepgram.KEEP_UNUSED", 0.1)

        async with create_http_client() as http:
            deepgram = DeepgramClient("test-key", http)

            async def ask():
                await deepgram.post("/listen", {}, b"", "audio/raw")

            await ask()
            await ask()
            assert len(connections) == 1  # a fresh connection is used again
            await asyncio.sleep(0.2)
            await ask()
            assert len(connections) == 2
