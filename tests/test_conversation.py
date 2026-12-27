import asyncio

import pytest

from server.errors import ServiceError

TIMES_UNTIL_SOUND = [
    "end_noticed",
    "first_words",
    "first_sentence",
    "first_audio",
]


@pytest.mark.asyncio
async def test_a_turn_gives_text_sound_and_times(ask, page):
    trace = await ask()

    assert page.events == [
        ("question", "Hello?"),
        ("sentence", "Answer to: Hello?"),
        ("start_sound",),
        ("play", b"Answer to: Hello?"),
    ]
    assert set(trace.marks) == {*TIMES_UNTIL_SOUND, "llm_done", "tts_done"}


@pytest.mark.asyncio
async def test_the_page_gets_the_times_with_the_first_sound(ask, page):
    await ask()

    times = [page.marks[name] for name in TIMES_UNTIL_SOUND]
    assert times == sorted(times)


@pytest.mark.asyncio
async def test_the_agent_speaks_before_the_answer_is_complete(
    ask, conversation, page, stand_in, monkeypatch
):
    async def stream_reply(request):
        yield "One. "
        # Go on only after the page has the sound of "One."
        await asyncio.wait_for(page.has_sound.wait(), timeout=1)
        yield "Two. Three"
        yield "."

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    await ask()

    sounds = [event[1] for event in page.events if event[0] == "play"]
    assert sounds == [b"One.", b"Two.", b"Three."]
    assert page.events.count(("start_sound",)) == 1
    assert conversation.memory.messages[-1]["content"] == "One. Two. Three."


@pytest.mark.asyncio
async def test_the_agent_remembers_earlier_turns(ask, stand_in):
    stand_in.question = "First"
    await ask()
    stand_in.question = "Second"
    await ask()

    assert stand_in.requests[0] == [{"role": "user", "content": "First"}]
    assert stand_in.requests[1] == [
        {"role": "user", "content": "First"},
        {"role": "assistant", "content": "Answer to: First"},
        {"role": "user", "content": "Second"},
    ]


@pytest.mark.asyncio
async def test_a_failed_turn_is_not_remembered(ask, conversation, stand_in):
    stand_in.speak_error = ServiceError("Deepgram took too long.")
    with pytest.raises(ServiceError, match="took too long"):
        await ask()

    assert conversation.memory.messages == []
    assert not stand_in.is_speech_open

    stand_in.speak_error = None
    await ask()
    assert len(conversation.memory.messages) == 2


@pytest.mark.asyncio
async def test_when_the_language_model_fails_the_voice_stops_too(
    ask, conversation, page, stand_in, monkeypatch
):
    async def stream_reply(request):
        yield "One. "
        await page.has_sound.wait()
        raise ServiceError("The AI model stopped.")

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    with pytest.raises(ServiceError, match="The AI model stopped"):
        await ask()
    assert not stand_in.is_speech_open
    assert conversation.memory.messages == []


@pytest.mark.asyncio
async def test_a_stopped_turn_closes_everything(
    ask, conversation, page, stand_in, monkeypatch
):
    async def stream_reply(request):
        yield "One. "
        await asyncio.sleep(60)

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    turn = asyncio.create_task(ask())
    await page.has_sound.wait()
    turn.cancel()
    with pytest.raises(asyncio.CancelledError):
        await turn

    assert not stand_in.is_speech_open
    assert conversation.memory.messages == []


@pytest.mark.asyncio
async def test_no_sound_from_deepgram_is_explained(ask, stand_in):
    stand_in.is_silent = True
    with pytest.raises(ServiceError, match="sent no sound"):
        await ask()
