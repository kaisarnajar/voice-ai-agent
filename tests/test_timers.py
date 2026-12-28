import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
import pytest_asyncio

from server.call.conversation import TIMER_NOTE
from server.call.state import State
from server.records.trace import Trace
from server.tools.registry import ToolError
from server.tools.timers import MOST_TIMERS, Timers, find_seconds_until

EVENING = datetime(2026, 12, 27, 23, 50, tzinfo=ZoneInfo("Asia/Kolkata"))


@pytest.fixture
def announced():
    return []


@pytest_asyncio.fixture
async def timers(announced):
    async def announce(text):
        announced.append(text)

    timers = Timers(announce, clock=lambda: EVENING)
    yield timers
    timers.close()


@pytest.mark.asyncio
async def test_a_timer_ends_and_is_gone(timers, announced):
    result = await timers.start_timer(0.01, "tea")
    assert result["number"] == 1
    assert announced == []
    await asyncio.sleep(0.03)
    assert announced == ["Time is up: tea."]
    assert (await timers.list_timers())["timers"] == []


@pytest.mark.asyncio
async def test_a_cancelled_timer_stays_silent(timers, announced):
    await timers.start_timer(0.01, "tea")
    await timers.start_timer(600, "pasta")
    await timers.cancel_timer(1)
    await asyncio.sleep(0.03)
    assert announced == []
    pasta = {"number": 2, "text": "pasta", "ends": "Monday, 28 December 2026, 00:00:00"}
    assert (await timers.list_timers())["timers"] == [pasta]
    with pytest.raises(ToolError, match="no timer 1"):
        await timers.cancel_timer(1)


@pytest.mark.asyncio
async def test_a_reminder_has_a_time_of_the_day(timers):
    result = await timers.set_reminder("07:30", "call the doctor")
    assert result["ends"] == "Monday, 28 December 2026, 07:30:00"


@pytest.mark.parametrize(
    ("time", "seconds"), [("23:51", 60), ("23:50", 24 * 3600), ("00:00", 600)]
)
def test_the_next_time_of_the_day_is_used(time, seconds):
    assert find_seconds_until(time, EVENING) == seconds


@pytest.mark.parametrize("time", ["", "5 pm", "25:00", "soon"])
def test_an_unclear_time_is_explained(time):
    with pytest.raises(ToolError, match="like 17:30"):
        find_seconds_until(time, EVENING)


@pytest.mark.asyncio
async def test_wrong_and_too_many_timers_are_refused(timers):
    for seconds in (0, -5, 24 * 3600 + 1):
        with pytest.raises(ToolError, match="24 hours"):
            await timers.start_timer(seconds, "tea")
    for _ in range(MOST_TIMERS):
        await timers.start_timer(600, "tea")
    with pytest.raises(ToolError, match="too many"):
        await timers.start_timer(600, "tea")


@pytest.mark.asyncio
async def test_the_agent_speaks_when_a_timer_ends(session, browser, stand_in):
    await session.timers.start_timer(0.01, "tea")
    await browser.wait_for("turn_done")
    assert {"type": "question", "text": ""} in browser.messages
    assert {"type": "sentence", "text": "Time is up: tea."} in browser.messages
    assert stand_in.requests == []  # no language model is needed
    await session.finish_playback(1)
    assert session.state is State.LISTENING
    assert session.conversation.memory.messages == [
        {"role": "user", "content": TIMER_NOTE},
        {"role": "assistant", "content": "Time is up: tea."},
    ]
    await session.close()


@pytest.mark.asyncio
async def test_two_announcements_wait_until_nobody_talks(session, browser):
    session.state = State.USER_SPEAKING
    await session.announce("One.")
    await session.announce("Two.")
    assert session.reply_id == 0

    await session.stop(0.0)  # now it is quiet
    await browser.wait_for("turn_done")
    assert session.reply_id == 1
    assert session.announcements == ["Two."]

    browser.messages.clear()
    await session.finish_playback(1)
    await browser.wait_for("turn_done")
    assert session.reply_id == 2
    await session.close()


@pytest.mark.asyncio
async def test_an_okay_to_a_reminder_is_no_yes_to_an_older_question(conversation, page):
    conversation.tool_runner.confirmation.waiting_call = "an older action"
    await conversation.announce("Time is up: tea.", page, Trace(turn_id=1))
    assert conversation.tool_runner.confirmation.take_confirmed_call("Okay.") is None


@pytest.mark.asyncio
async def test_no_timer_survives_the_call(session):
    await session.timers.start_timer(600, "tea")
    task = session.timers.timers[1].task
    await session.close()
    await asyncio.sleep(0)
    assert task.cancelled()
