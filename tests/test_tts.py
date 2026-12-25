"""Tests for text to speech. A pretend Deepgram answers, so no key is needed.

The errors that both Deepgram services share are tested in test_stt.py.
"""

import json

import httpx
import pytest

from server.deepgram import DeepgramClient
from server.errors import ServiceError
from server.tts import DeepgramTextToSpeech

SOUND = bytes([1, 2, 3, 4])


async def speak(pretend_deepgram, text="Hello there."):
    """Run speak(). The function we pass in plays the part of Deepgram."""
    transport = httpx.MockTransport(pretend_deepgram)
    async with httpx.AsyncClient(transport=transport) as http:
        tts = DeepgramTextToSpeech("test-voice", DeepgramClient("test-key", http))
        return await tts.speak(text)


@pytest.mark.asyncio
async def test_text_is_sent_and_sound_comes_back():
    requests = []

    def pretend_deepgram(request):
        requests.append(request)
        return httpx.Response(200, content=SOUND)

    assert await speak(pretend_deepgram, "Bonjour, café!") == SOUND

    request = requests[0]
    assert request.url.path == "/v1/speak"
    assert request.headers["Authorization"] == "Token test-key"
    assert request.headers["Content-Type"] == "application/json"
    assert json.loads(request.content) == {"text": "Bonjour, café!"}
    assert dict(request.url.params) == {
        "model": "test-voice",
        "encoding": "linear16",
        "sample_rate": "24000",
        "container": "none",
    }


@pytest.mark.asyncio
async def test_no_sound_is_an_error():
    with pytest.raises(ServiceError, match="no sound"):
        await speak(lambda request: httpx.Response(200, content=b""))


@pytest.mark.asyncio
async def test_a_failed_request_is_an_error():
    with pytest.raises(ServiceError, match="error 500"):
        await speak(lambda request: httpx.Response(500))
