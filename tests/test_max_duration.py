import asyncio

import pytest
import pytest_asyncio
from test_barge_in import say, say_everything, set_heard_seconds
from test_confirm import QUESTION, SAVE_TEA, saved  # noqa: F401
from test_idle import (  # noqa: F401
    CLIP,
    GOODBYE,
    conversation,
    finish_reply,
    get_sentences,
    has_ended,
)

from server.call.state import State
from server.call.time_limit import TimeLimit
from server.hearing.flux import TurnChange
from server.speaking.canned import LINES
from server.thinking.llm import ToolRequest

WARNING = LINES["one_minute_left"]


@pytest.mark.asyncio
async def test_the_limit_is_fifteen_minutes():
    now = 0
    events = []

    async def sleep(seconds):
        nonlocal now
        now += seconds

    async def speak():
        events.append((now / 60, limit.take_line()))

    async def end_call():
        events.append((now / 60, "end"))

    limit = TimeLimit(speak, end_call, sleep)
    await limit.run()
    assert events == [(14, WARNING), (15, GOODBYE), (15.5, "end")]


class Clock:
    """The time limit sleeps until the test moves it on."""

    def __init__(self):
        self.steps = asyncio.Queue()

    async def sleep(self, seconds):
        await self.steps.get()

    async def move_on(self):
        self.steps.put_nowait(None)
        await asyncio.sleep(0.02)


@pytest_asyncio.fixture
async def clock(session, services, monkeypatch):
    """The call is running."""
    clock = Clock()
    session.time_limit.sleep = clock.sleep
    monkeypatch.setattr("server.call.session.TIME_FOR_LAST_WORDS", 0.01)
    monkeypatch.setattr("server.call.session.LONGEST_WAIT_FOR_BROWSER", 0.01)
    services.canned_audio.save(WARNING, CLIP)
    services.canned_audio.save(GOODBYE, CLIP)
    session.start()
    yield clock
    await session.close()


def get_line(browser):
    return " ".join(get_sentences(browser))


@pytest.mark.asyncio
async def test_a_silent_call_is_warned_and_then_closed(
    clock, session, browser, stand_in
):
    await session.timers.start_timer(60, "tea")
    await clock.move_on()
    assert get_line(browser) == WARNING
    await finish_reply(session, browser)
    await clock.move_on()
    assert get_line(browser) == GOODBYE
    assert not has_ended(browser)
    await finish_reply(session, browser)
    await browser.wait_for("call_ended")
    await asyncio.sleep(0.01)
    assert stand_in.requests == []
    assert session.conversation.memory.messages == []
    assert session.time_limit.task.cancelled()


@pytest.mark.asyncio
async def test_the_lines_wait_until_nobody_talks(clock, session, browser):
    await say(session, "What is", TurnChange.STARTED)
    await clock.move_on()
    assert get_sentences(browser) == []
    await say(session, "What is a comet?", TurnChange.ENDED)
    await finish_reply(session, browser)
    await browser.wait_for("turn_done")
    assert get_line(browser) == WARNING

    await clock.move_on()
    assert get_line(browser) == WARNING
    await finish_reply(session, browser)
    await browser.wait_for("turn_done")
    assert get_line(browser) == GOODBYE


@pytest.mark.asyncio
async def test_a_question_over_the_last_goodbye_only_delays_the_end(
    clock, session, browser, stand_in, monkeypatch
):
    await clock.move_on()
    await finish_reply(session, browser)
    await clock.move_on()
    set_heard_seconds(session, 0.5, monkeypatch)
    browser.messages.clear()
    await say_everything(session, "Wait, what is a comet?")
    await finish_reply(session, browser)
    assert len(stand_in.requests) == 1
    await browser.wait_for("turn_done")
    assert get_line(browser) == GOODBYE
    await finish_reply(session, browser)
    await browser.wait_for("call_ended")


@pytest.mark.asyncio
@pytest.mark.parametrize("change", [TurnChange.STARTED, TurnChange.ENDED])
async def test_nobody_can_talk_for_ever(clock, session, browser, change):
    await say(session, "And then", TurnChange.STARTED)
    if change is TurnChange.ENDED:
        await say(session, "And then", change)  # the agent talks now
    for _ in range(3):
        assert not has_ended(browser)
        await clock.move_on()
    assert has_ended(browser)
    assert session.state is State.LISTENING
    assert not session.listener.is_running()
    assert WARNING not in get_line(browser)


@pytest.mark.asyncio
async def test_each_start_has_its_own_limit(clock, session, browser):
    await say(session, "What is", TurnChange.STARTED)
    await clock.move_on()
    await session.stop(heard_seconds=0)
    await clock.move_on()
    assert get_sentences(browser) == []  # the waiting warning is forgotten

    clock.steps = asyncio.Queue()
    session.start()
    await clock.move_on()
    assert get_line(browser) == WARNING


@pytest.mark.asyncio
async def test_a_yes_after_the_warning_approves_nothing(
    clock,
    session,
    browser,
    reply_with,
    saved,  # noqa: F811
):
    reply_with([ToolRequest("", [SAVE_TEA])], ["Done."])
    await say_everything(session, "Save tea.")
    await finish_reply(session, browser)
    await clock.move_on()
    await finish_reply(session, browser)
    await say_everything(session, "Yes.")
    await browser.wait_for("turn_done")
    assert get_line(browser) == QUESTION
    assert saved == []


@pytest.mark.asyncio
async def test_no_task_is_left_after_the_call(clock, session):
    await session.close()
    assert session.time_limit.task.done()
