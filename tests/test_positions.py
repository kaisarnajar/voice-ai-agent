import json
from contextlib import asynccontextmanager

import pytest
from local_deepgram import connect_to

from server.errors import ServiceError
from server.speaking.tts import DeepgramTextToSpeech

HALF_A_SECOND = bytes(24_000)
SENTENCE_END = json.dumps({"type": "Flushed"})


@asynccontextmanager
async def open_voice(messages, monkeypatch):
    async def pretend_deepgram(ws):
        for message in messages:
            await ws.send(message)

    async with connect_to(pretend_deepgram, monkeypatch) as deepgram:
        tts = DeepgramTextToSpeech("test-voice", deepgram)
        async with tts.open_stream() as stream:
            yield stream


@pytest.mark.asyncio
async def test_each_sentence_ends_where_its_sound_ends(monkeypatch):
    first = [HALF_A_SECOND, SENTENCE_END]
    second = [HALF_A_SECOND, HALF_A_SECOND, HALF_A_SECOND, SENTENCE_END]
    async with open_voice(first + second, monkeypatch) as stream:
        async for _ in stream.listen():
            pass
        assert stream.sentence_ends == [0.5, 2.0]


@pytest.mark.asyncio
async def test_the_ends_are_known_while_the_agent_still_speaks(monkeypatch):
    sentence = [HALF_A_SECOND, SENTENCE_END]
    async with open_voice(sentence * 3, monkeypatch) as stream:
        ends_at_each_piece = []
        async for _ in stream.listen():
            ends_at_each_piece.append(list(stream.sentence_ends))
        assert ends_at_each_piece == [[], [0.5], [0.5, 1.0]]


@pytest.mark.asyncio
async def test_an_unfinished_sentence_has_no_end(monkeypatch):
    messages = [HALF_A_SECOND, SENTENCE_END, HALF_A_SECOND]
    async with open_voice(messages, monkeypatch) as stream:
        stream.sentences_sent = 2
        with pytest.raises(ServiceError):
            async for _ in stream.listen():
                pass
        assert stream.sentence_ends == [0.5]
