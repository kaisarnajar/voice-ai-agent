"""Tests for speech to text. A pretend Deepgram answers, so no key is needed."""

import httpx
import pytest

from server.deepgram import DeepgramClient
from server.errors import ServiceError
from server.stt import DeepgramSpeechToText

AUDIO = bytes(640)


async def transcribe(pretend_deepgram):
    """Run transcribe(). The function we pass in plays the part of Deepgram."""
    transport = httpx.MockTransport(pretend_deepgram)
    async with httpx.AsyncClient(transport=transport) as http:
        stt = DeepgramSpeechToText("nova-3", DeepgramClient("test-key", http))
        return await stt.transcribe(AUDIO)


def answer_with(text):
    alternatives = [{"transcript": text}]
    return httpx.Response(
        200, json={"results": {"channels": [{"alternatives": alternatives}]}}
    )


@pytest.mark.asyncio
async def test_audio_is_sent_and_text_comes_back():
    requests = []

    def pretend_deepgram(request):
        requests.append(request)
        return answer_with("Hello there.")

    assert await transcribe(pretend_deepgram) == "Hello there."

    request = requests[0]
    assert request.method == "POST"
    assert request.content == AUDIO
    assert request.headers["Authorization"] == "Token test-key"
    assert dict(request.url.params) == {
        "model": "nova-3",
        "encoding": "linear16",
        "sample_rate": "16000",
        "smart_format": "true",
    }


@pytest.mark.asyncio
async def test_silence_gives_empty_text():
    assert await transcribe(lambda request: answer_with("")) == ""


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx.Response(401), "Check DEEPGRAM_API_KEY"),
        (httpx.Response(500), "error 500"),
        (httpx.Response(200, text="not json"), "do not understand"),
        (httpx.Response(200, json={"results": {"channels": []}}), "do not understand"),
    ],
)
async def test_a_bad_answer_is_explained(response, error):
    with pytest.raises(ServiceError, match=error):
        await transcribe(lambda request: response)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("problem", "error"),
    [
        (httpx.ReadTimeout("too slow"), "took too long"),
        (httpx.ConnectError("no internet"), "could not reach"),
    ],
)
async def test_a_failed_connection_is_explained(problem, error):
    def pretend_deepgram(request):
        raise problem

    with pytest.raises(ServiceError, match=error):
        await transcribe(pretend_deepgram)
