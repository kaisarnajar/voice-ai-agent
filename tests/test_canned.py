import asyncio
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

from server.config import load_settings
from server.deepgram import NOT_REACHED, DeepgramClient
from server.errors import ServiceError
from server.main import app
from server.speaking.canned import LINES, CannedAudio
from server.speaking.tts import DeepgramTextToSpeech

GREETING = LINES["greeting"]
SOUND = b"\1\2" * 100


class StandInVoice(DeepgramTextToSpeech):
    def __init__(self, model="test-voice", pieces=(SOUND,), error=None):
        super().__init__(model, DeepgramClient("test-key"))
        self.pieces = pieces
        self.error = error
        self.requests = 0

    @asynccontextmanager
    async def open_stream(self):
        self.requests += 1
        if self.error:
            raise self.error
        yield self

    async def speak(self, text):
        pass

    async def finish(self):
        pass

    async def listen(self):
        for piece in self.pieces:
            yield piece


@pytest.mark.asyncio
async def test_a_second_start_makes_no_request(tmp_path):
    voice = StandInVoice(pieces=[SOUND, SOUND])
    for _ in range(2):
        canned_audio = CannedAudio(voice)
        await canned_audio.make_missing_clips()
        assert canned_audio.get_clip(GREETING) == SOUND * 2
    assert voice.requests == len(LINES)
    clips = list((tmp_path / "clips").iterdir())
    assert len(clips) == len(LINES)  # nothing unfinished


@pytest.mark.asyncio
async def test_another_voice_needs_its_own_clip():
    await CannedAudio(StandInVoice()).make_missing_clips()
    assert CannedAudio(StandInVoice("other-voice")).get_clip(GREETING) is None


@pytest.mark.asyncio
@pytest.mark.parametrize("broken_clip", [b"", b"\1\2\3"])
async def test_a_broken_clip_is_made_again(broken_clip):
    canned_audio = CannedAudio(StandInVoice())
    canned_audio.save(GREETING, broken_clip)
    assert canned_audio.get_clip(GREETING) is None
    await canned_audio.make_missing_clips()
    assert canned_audio.get_clip(GREETING) == SOUND


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "voice",
    [
        StandInVoice(error=ServiceError(NOT_REACHED)),
        StandInVoice(error=ValueError("A bug.")),
        StandInVoice(pieces=[]),
        StandInVoice(pieces=[b"\1\2\3"]),
    ],
)
async def test_a_failure_is_only_logged(voice, caplog):
    canned_audio = CannedAudio(voice)
    await canned_audio.make_missing_clips()
    assert "Cannot make the clip greeting" in caplog.text
    assert canned_audio.get_clip(GREETING) is None


def test_the_server_does_not_wait_for_the_clips(services, monkeypatch):
    changes = []

    async def never_finish():
        changes.append("started")
        try:
            await asyncio.sleep(60)
        finally:
            changes.append("closed")

    monkeypatch.setattr(services.canned_audio, "make_missing_clips", never_finish)
    settings = load_settings({})
    monkeypatch.setattr("server.main.load_settings", lambda: settings)
    monkeypatch.setattr("server.main.create_services", lambda settings: services)
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert changes == ["started"]
    assert changes == ["started", "closed"]
