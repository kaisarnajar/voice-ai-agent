"""Tests for a whole turn. Small stand-ins play the three AI services."""

import asyncio
import json

import pytest

from server.errors import ServiceError
from server.pipeline import Conversation

AUDIO = bytes(640)


class StandInPage:
    """Remembers everything that the page gets, in order."""

    def __init__(self):
        self.events = []
        self.has_sound = asyncio.Event()

    async def show_question(self, text):
        self.events.append(("question", text))

    async def show_sentence(self, text):
        self.events.append(("sentence", text))

    async def start_sound(self):
        self.events.append(("start_sound",))

    async def play(self, piece):
        self.events.append(("play", piece))
        self.has_sound.set()


@pytest.fixture
def page():
    return StandInPage()


@pytest.fixture
def conversation(services, tmp_path):
    return Conversation(services, tmp_path / "traces.jsonl")


def read_traces(conversation):
    lines = conversation.trace_file.read_text().splitlines()
    return [json.loads(line) for line in lines]


@pytest.mark.asyncio
async def test_a_turn_gives_text_sound_and_times(conversation, page):
    trace = await conversation.run_turn(AUDIO, page)

    assert page.events == [
        ("question", "Hello?"),
        ("sentence", "Answer to: Hello?"),
        ("start_sound",),
        ("play", b"Answer to: Hello?"),
    ]
    [saved] = read_traces(conversation)
    assert saved["turn_id"] == 1
    assert saved["status"] == "done"
    assert set(saved["marks"]) == {"stt_done", "llm_done", "first_audio", "tts_done"}
    assert saved["marks"] == trace.marks


@pytest.mark.asyncio
async def test_the_agent_speaks_before_the_answer_is_complete(
    conversation, page, stand_in, monkeypatch
):
    async def stream_reply(messages):
        yield "One. "
        # Go on only after the page has the sound of "One."
        await asyncio.wait_for(page.has_sound.wait(), timeout=1)
        yield "Two. Three"
        yield "."

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    await conversation.run_turn(AUDIO, page)

    sounds = [event[1] for event in page.events if event[0] == "play"]
    assert sounds == [b"One.", b"Two.", b"Three."]
    assert page.events.count(("start_sound",)) == 1
    assert conversation.messages[-1]["content"] == "One. Two. Three."


@pytest.mark.asyncio
async def test_the_agent_remembers_earlier_turns(conversation, page, stand_in):
    stand_in.question = "First"
    await conversation.run_turn(AUDIO, page)
    stand_in.question = "Second"
    await conversation.run_turn(AUDIO, page)

    assert stand_in.requests[0] == [{"role": "user", "content": "First"}]
    assert stand_in.requests[1] == [
        {"role": "user", "content": "First"},
        {"role": "assistant", "content": "Answer to: First"},
        {"role": "user", "content": "Second"},
    ]


@pytest.mark.asyncio
async def test_a_failed_turn_is_saved_but_not_remembered(conversation, page, stand_in):
    stand_in.speak_error = ServiceError("Deepgram took too long.")
    with pytest.raises(ServiceError, match="took too long"):
        await conversation.run_turn(AUDIO, page)

    assert conversation.messages == []
    assert not stand_in.is_speech_open
    assert read_traces(conversation)[0]["status"] == "error"

    # The next turn works again.
    stand_in.speak_error = None
    await conversation.run_turn(AUDIO, page)
    assert len(conversation.messages) == 2
    assert read_traces(conversation)[1]["turn_id"] == 2


@pytest.mark.asyncio
async def test_when_the_language_model_fails_the_voice_stops_too(
    conversation, page, stand_in, monkeypatch
):
    async def stream_reply(messages):
        yield "One. "
        await page.has_sound.wait()
        raise ServiceError("The AI model stopped.")

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    with pytest.raises(ServiceError, match="The AI model stopped"):
        await conversation.run_turn(AUDIO, page)
    assert not stand_in.is_speech_open
    assert conversation.messages == []


@pytest.mark.asyncio
async def test_a_stopped_turn_closes_everything(
    conversation, page, stand_in, monkeypatch
):
    async def stream_reply(messages):
        yield "One. "
        await asyncio.sleep(60)

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    turn = asyncio.create_task(conversation.run_turn(AUDIO, page))
    await page.has_sound.wait()
    turn.cancel()
    with pytest.raises(asyncio.CancelledError):
        await turn

    assert not stand_in.is_speech_open
    assert conversation.messages == []
    assert read_traces(conversation)[0]["status"] == "stopped"


@pytest.mark.asyncio
async def test_silence_does_not_reach_the_language_model(conversation, page, stand_in):
    stand_in.question = ""
    with pytest.raises(ServiceError, match="did not hear anything"):
        await conversation.run_turn(AUDIO, page)
    assert stand_in.requests == []


@pytest.mark.asyncio
async def test_no_sound_from_the_microphone_is_explained(conversation, page):
    with pytest.raises(ServiceError, match="did not hear anything"):
        await conversation.run_turn(b"", page)


@pytest.mark.asyncio
async def test_no_sound_from_deepgram_is_explained(conversation, page, stand_in):
    stand_in.is_silent = True
    with pytest.raises(ServiceError, match="sent no sound"):
        await conversation.run_turn(AUDIO, page)
