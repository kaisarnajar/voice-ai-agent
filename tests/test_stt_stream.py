"""Tests for live speech to text. A small local server plays Deepgram.

The errors that both streams share are tested in test_tts_stream.py.
"""

import json
from contextlib import asynccontextmanager

import pytest
from local_deepgram import connect_to

from server.errors import ServiceError
from server.stt import DeepgramSpeechToText, Transcript

FRAME = bytes(640)


def make_result(text, is_final):
    """The same form as Deepgram sends it."""
    channel = {"alternatives": [{"transcript": text, "confidence": 0.9}]}
    return json.dumps({"type": "Results", "is_final": is_final, "channel": channel})


@asynccontextmanager
async def open_transcript(pretend_deepgram, monkeypatch):
    async with connect_to(pretend_deepgram, monkeypatch) as deepgram:
        stt = DeepgramSpeechToText("test-model", deepgram)
        async with stt.open_stream() as stream:
            yield stream


@pytest.mark.asyncio
async def test_text_arrives_while_the_user_is_still_talking(monkeypatch):
    received = []
    paths = []

    async def pretend_deepgram(ws):
        paths.append(ws.request.path)
        received.append(await ws.recv())
        await ws.send(make_result("Tell me for", is_final=False))
        received.append(await ws.recv())
        received.append(json.loads(await ws.recv()))
        await ws.send(make_result("Tell me four facts.", is_final=True))
        await ws.send(json.dumps({"type": "Metadata"}))

    async with open_transcript(pretend_deepgram, monkeypatch) as stream:
        transcripts = stream.listen()
        await stream.send_audio(FRAME)
        assert await anext(transcripts) == Transcript("Tell me for", is_final=False)

        await stream.send_audio(FRAME)
        await stream.finish()
        rest = [transcript async for transcript in transcripts]
        assert rest == [Transcript("Tell me four facts.", is_final=True)]

    assert received == [FRAME, FRAME, {"type": "CloseStream"}]
    [path] = paths
    assert path == (
        "/v1/listen?model=test-model&encoding=linear16&sample_rate=16000"
        "&smart_format=true&interim_results=true"
    )


@pytest.mark.asyncio
async def test_a_connection_that_closes_too_early_is_explained(monkeypatch):
    async def leave_too_early(ws):
        await ws.recv()
        await ws.send(make_result("Tell me", is_final=False))

    async with open_transcript(leave_too_early, monkeypatch) as stream:
        await stream.send_audio(FRAME)
        transcripts = stream.listen()
        await anext(transcripts)
        with pytest.raises(ServiceError, match="lost the connection"):
            await anext(transcripts)


@pytest.mark.asyncio
async def test_a_problem_at_deepgram_is_explained_and_logged(monkeypatch, caplog):
    async def fail(ws):
        await ws.close(1011, "no audio arrived")

    async with open_transcript(fail, monkeypatch) as stream:
        with pytest.raises(ServiceError, match="lost the connection"):
            await anext(stream.listen())
    assert "no audio arrived" in caplog.text
