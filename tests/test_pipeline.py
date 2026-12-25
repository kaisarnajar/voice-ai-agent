"""Tests for a whole turn. Small stand-ins play the three AI services."""

import json

import pytest

from server.errors import ServiceError
from server.pipeline import Conversation

AUDIO = bytes(640)
SOUND = bytes([1, 2, 3, 4])  # what the stand-in says


@pytest.fixture
def conversation(services, tmp_path):
    return Conversation(services, tmp_path / "traces.jsonl")


def read_traces(conversation):
    lines = conversation.trace_file.read_text().splitlines()
    return [json.loads(line) for line in lines]


@pytest.mark.asyncio
async def test_a_turn_gives_text_sound_and_times(conversation):
    turn = await conversation.run_turn(AUDIO)

    assert turn.question == "Hello?"
    assert turn.answer == "Answer to: Hello?"
    assert turn.sound == SOUND

    [saved] = read_traces(conversation)
    assert saved["turn_id"] == 1
    assert saved["status"] == "done"
    assert list(saved["marks"]) == ["stt_done", "llm_done", "tts_done"]
    assert saved["marks"] == turn.trace.marks


@pytest.mark.asyncio
async def test_the_agent_remembers_earlier_turns(conversation, stand_in):
    stand_in.question = "First"
    await conversation.run_turn(AUDIO)
    stand_in.question = "Second"
    await conversation.run_turn(AUDIO)

    assert stand_in.requests[0] == [{"role": "user", "content": "First"}]
    assert stand_in.requests[1] == [
        {"role": "user", "content": "First"},
        {"role": "assistant", "content": "Answer to: First"},
        {"role": "user", "content": "Second"},
    ]


@pytest.mark.asyncio
async def test_a_failed_turn_is_saved_but_not_remembered(conversation, stand_in):
    stand_in.speak_error = ServiceError("Deepgram took too long.")
    with pytest.raises(ServiceError, match="took too long"):
        await conversation.run_turn(AUDIO)

    assert conversation.messages == []
    [saved] = read_traces(conversation)
    assert saved["status"] == "error"
    assert list(saved["marks"]) == ["stt_done", "llm_done"]

    # The next turn works again.
    stand_in.speak_error = None
    await conversation.run_turn(AUDIO)
    assert len(conversation.messages) == 2
    assert read_traces(conversation)[1]["turn_id"] == 2


@pytest.mark.asyncio
async def test_silence_does_not_reach_the_language_model(conversation, stand_in):
    stand_in.question = ""
    with pytest.raises(ServiceError, match="did not hear anything"):
        await conversation.run_turn(AUDIO)
    assert stand_in.requests == []


@pytest.mark.asyncio
async def test_no_sound_at_all_is_explained(conversation):
    with pytest.raises(ServiceError, match="did not hear anything"):
        await conversation.run_turn(b"")
