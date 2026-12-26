import asyncio

import pytest
import pytest_asyncio
from voice import QUESTION

from server.history import INTERRUPTED
from server.state import State

USER = {"role": "user", "content": "Hello?"}


def agent(text):
    return {"role": "assistant", "content": text}


@pytest_asyncio.fixture
async def ask_out_loud(session, browser):
    async def run(wait_for):
        browser.messages.clear()
        session.start()
        for frame in QUESTION:
            session.add_audio(frame)
        await browser.wait_for(wait_for)

    yield run
    await session.close()


@pytest.fixture
def written(stand_in, monkeypatch):
    """The model writes two sentences, and then one more for each wait."""
    pieces = []

    async def stream_reply(messages):
        stand_in.requests.append(messages)
        for piece in ["One two. ", "Three four. "]:
            pieces.append(piece)
            yield piece
        while True:
            await asyncio.sleep(0.01)
            pieces.append("More. ")
            yield "More. "

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    return pieces


@pytest.mark.asyncio
async def test_after_a_stop_nothing_more_is_written(ask_out_loud, session, written):
    await ask_out_loud(wait_for="audio_start")
    await session.stop(heard_seconds=1)
    count = len(written)
    await asyncio.sleep(0.05)

    assert len(written) == count
    assert not session.turn_tasks


@pytest.mark.asyncio
async def test_only_the_heard_part_is_remembered(ask_out_loud, session, written):
    await ask_out_loud(wait_for="audio_start")
    await asyncio.sleep(0.03)
    await session.stop(heard_seconds=1.5)  # each sentence takes one second

    remembered = [USER, agent(f"One two. Three… {INTERRUPTED}")]
    assert session.conversation.messages == remembered


@pytest.mark.asyncio
async def test_a_completely_written_answer_is_cut_too(ask_out_loud, session):
    await ask_out_loud(wait_for="turn_done")
    assert session.conversation.messages == [USER, agent("Answer to: Hello?")]

    await session.stop(heard_seconds=0.4)
    assert session.conversation.messages == [USER, agent(f"Answer… {INTERRUPTED}")]


@pytest.mark.asyncio
async def test_a_stop_before_the_first_sound(ask_out_loud, session, stand_in):
    stand_in.is_silent = True
    await ask_out_loud(wait_for="question")
    await session.stop(heard_seconds=0)
    assert session.conversation.messages == [USER, agent(INTERRUPTED)]


@pytest.mark.asyncio
async def test_a_stop_after_the_answer_changes_nothing(ask_out_loud, session):
    await ask_out_loud(wait_for="turn_done")
    await session.finish_playback(1)
    await session.stop(heard_seconds=0)
    assert session.conversation.messages == [USER, agent("Answer to: Hello?")]


@pytest.mark.asyncio
async def test_a_turn_that_has_not_begun_keeps_the_last_one(ask_out_loud, session):
    await ask_out_loud(wait_for="turn_done")
    session.start_turn("Next?")  # its task has not run yet
    assert session.state is State.AGENT_TURN
    await session.stop(heard_seconds=0)
    assert session.conversation.messages == [USER, agent("Answer to: Hello?")]


@pytest.mark.asyncio
async def test_the_next_question_sees_only_the_heard_part(
    ask_out_loud, session, stand_in
):
    await ask_out_loud(wait_for="turn_done")
    await session.stop(heard_seconds=0.4)
    await ask_out_loud(wait_for="turn_done")
    assert stand_in.requests[1] == [USER, agent(f"Answer… {INTERRUPTED}"), USER]
