import asyncio
import json
from contextlib import asynccontextmanager
from http import HTTPStatus

import pytest
from local_deepgram import connect_to

from server.deepgram import DeepgramClient
from server.errors import ServiceError
from server.tts import DeepgramTextToSpeech


@asynccontextmanager
async def open_voice(pretend_deepgram, monkeypatch, **options):
    async with connect_to(pretend_deepgram, monkeypatch, **options) as deepgram:
        tts = DeepgramTextToSpeech("test-voice", deepgram)
        async with tts.open_stream() as stream:
            yield stream


async def speak_like_deepgram(ws):
    await ws.send(json.dumps({"type": "Metadata"}))
    text = ""
    async for data in ws:
        message = json.loads(data)
        if message["type"] == "Speak":
            text = message["text"]
        if message["type"] == "Flush":
            await ws.send(f"{text} 1".encode())
            await ws.send(f"{text} 2".encode())
            await ws.send(json.dumps({"type": "Flushed"}))
        if message["type"] == "Close":
            return


@pytest.mark.asyncio
async def test_messages_go_out_in_order_and_with_our_key(monkeypatch):
    received = []
    requests = []

    async def pretend_deepgram(ws):
        requests.append(ws.request)
        async for data in ws:
            received.append(json.loads(data))
            if received[-1]["type"] == "Close":
                return

    async with open_voice(pretend_deepgram, monkeypatch) as stream:
        await stream.speak("Hello.")
        await stream.speak("Bonjour, café!")
        await stream.finish()
        await stream.socket.ws.wait_closed()

    assert received == [
        {"type": "Speak", "text": "Hello."},
        {"type": "Flush"},
        {"type": "Speak", "text": "Bonjour, café!"},
        {"type": "Flush"},
        {"type": "Close"},
    ]
    assert requests[0].headers["Authorization"] == "Token test-key"
    assert requests[0].path == (
        "/v1/speak?model=test-voice&encoding=linear16&sample_rate=24000"
    )


@pytest.mark.asyncio
async def test_sound_arrives_before_the_next_sentence_is_sent(monkeypatch):
    async with open_voice(speak_like_deepgram, monkeypatch) as stream:
        sound = stream.listen()
        await stream.speak("One.")
        assert await anext(sound) == b"One. 1"
        assert await anext(sound) == b"One. 2"

        await stream.speak("Two.")
        await stream.finish()
        assert [piece async for piece in sound] == [b"Two. 1", b"Two. 2"]


@pytest.mark.asyncio
async def test_a_lost_connection_is_explained(monkeypatch):
    async def leave_too_early(ws):
        await ws.recv()
        await ws.send(b"half")

    async with open_voice(leave_too_early, monkeypatch) as stream:
        await stream.speak("Hello.")
        sound = stream.listen()
        assert await anext(sound) == b"half"
        with pytest.raises(ServiceError, match="lost the connection"):
            await anext(sound)
        with pytest.raises(ServiceError, match="lost the connection"):
            await stream.speak("Still there?")


@pytest.mark.asyncio
async def test_a_deepgram_error_is_explained(monkeypatch):
    async def fail(ws):
        await ws.send(json.dumps({"type": "Error", "description": "secret"}))
        await ws.wait_closed()

    async with open_voice(fail, monkeypatch) as stream:
        with pytest.raises(ServiceError, match="reported an error"):
            await anext(stream.listen())


@pytest.mark.asyncio
async def test_a_silent_deepgram_does_not_block_us_forever(monkeypatch):
    monkeypatch.setattr("server.deepgram.TIMEOUT", 0.05)

    async def say_nothing(ws):
        await ws.wait_closed()

    async with open_voice(say_nothing, monkeypatch) as stream:
        await stream.speak("Hello.")
        with pytest.raises(ServiceError, match="took too long"):
            async with asyncio.timeout(1):
                await anext(stream.listen())


@pytest.mark.asyncio
async def test_a_long_lookup_between_two_sentences_is_no_problem(monkeypatch):
    monkeypatch.setattr("server.deepgram.TIMEOUT", 0.05)

    async with open_voice(speak_like_deepgram, monkeypatch) as stream:

        async def speak_twice():
            await stream.speak("Let me look.")
            await asyncio.sleep(0.2)
            await stream.speak("Here it is.")
            await stream.finish()

        speaking = asyncio.create_task(speak_twice())
        async with asyncio.timeout(1):
            sounds = [sound async for sound in stream.listen()]
        await speaking
    assert sounds[-1] == b"Here it is. 2"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "error"),
    [
        (HTTPStatus.UNAUTHORIZED, "Check DEEPGRAM_API_KEY"),
        (HTTPStatus.TOO_MANY_REQUESTS, "error 429"),
    ],
)
async def test_a_refused_connection_is_explained(monkeypatch, status, error):
    def refuse(connection, request):
        return connection.respond(status, "No")

    with pytest.raises(ServiceError, match=error):
        async with open_voice(speak_like_deepgram, monkeypatch, process_request=refuse):
            pass


@pytest.mark.asyncio
async def test_no_internet_is_explained(monkeypatch):
    monkeypatch.setattr("server.deepgram.DEEPGRAM_SOCKET_URL", "ws://localhost:1")
    with pytest.raises(ServiceError, match="could not reach"):
        async with DeepgramClient("test-key").open_socket("/v1/speak", {}):
            pass


@pytest.mark.asyncio
async def test_the_connection_closes_when_we_stop_early(monkeypatch):
    closed = asyncio.Event()

    async def wait_for_the_end(ws):
        await ws.wait_closed()
        closed.set()

    with pytest.raises(KeyError):
        async with open_voice(wait_for_the_end, monkeypatch):
            raise KeyError  # for example, the language model failed
    assert closed.is_set()
