import pytest
import pytest_asyncio
from voice import QUESTION

from server.call.state import State


@pytest_asyncio.fixture
async def ask_out_loud(session, browser):
    async def run():
        browser.messages.clear()
        session.start()
        for frame in QUESTION:
            session.add_audio(frame)
        await browser.wait_for("turn_done")

    yield run
    await session.close()


@pytest.mark.asyncio
async def test_the_messages_and_the_sound_carry_the_reply_id(ask_out_loud, browser):
    await ask_out_loud()

    assert (await browser.wait_for("audio_start"))["reply_id"] == 1
    assert (await browser.wait_for("turn_done"))["reply_id"] == 1
    assert browser.sounds == [b"\0\0\0\1" + b"Answer to: Hello?"]


@pytest.mark.asyncio
async def test_a_late_message_for_an_old_reply_changes_nothing(
    ask_out_loud, session, browser
):
    await ask_out_loud()
    await session.stop(heard_seconds=0)
    await ask_out_loud()
    assert (await browser.wait_for("turn_done"))["reply_id"] == 2
    browser.messages.clear()

    await session.finish_playback(1)
    assert session.state is State.AGENT_TURN
    assert browser.messages == []

    await session.finish_playback(2)
    assert session.state is State.LISTENING


@pytest.mark.asyncio
async def test_the_old_id_is_refused_as_soon_as_a_new_turn_starts(session):
    session.reply_id = 1
    session.state = State.AGENT_TURN
    session.start_turn("Hello?")  # its task has not run yet

    await session.finish_playback(1)
    assert session.state is State.AGENT_TURN
    await session.close()
