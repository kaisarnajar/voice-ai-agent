import asyncio

import pytest
from voice import QUESTION

from server.call import session as session_module
from server.errors import ServiceError


async def ask(session, browser):
    for frame in QUESTION:
        session.add_audio(frame)
    await browser.wait_for("turn_done")


@pytest.fixture
def endless_warm_ups(stand_in, monkeypatch):
    warm_ups = []

    async def warm_up():
        warm_ups.append("started")
        await asyncio.sleep(60)

    monkeypatch.setattr(stand_in, "warm_up", warm_up)
    return warm_ups


@pytest.mark.asyncio
@pytest.mark.parametrize("error", [ServiceError("No answer."), ValueError("A bug.")])
async def test_a_failed_warm_up_is_only_logged(
    session, browser, stand_in, monkeypatch, caplog, error
):
    async def warm_up():
        raise error

    monkeypatch.setattr(stand_in, "warm_up", warm_up)
    session.start()
    await ask(session, browser)
    await session.close()

    assert "The warm-up failed" in caplog.text
    assert "error" not in [message["type"] for message in browser.messages]


@pytest.mark.asyncio
async def test_a_question_does_not_wait_for_the_warm_up(
    session, browser, endless_warm_ups
):
    session.start()
    await ask(session, browser)
    assert not session.warm_up_task.done()

    await session.close()
    assert asyncio.all_tasks() == {asyncio.current_task()}


@pytest.mark.asyncio
async def test_only_one_warm_up_runs_at_a_time(session, endless_warm_ups):
    for _ in range(3):
        session.start()
        await asyncio.sleep(0)
        await session.stop(heard_seconds=0)
    await session.close()
    assert endless_warm_ups == ["started"]


@pytest.mark.asyncio
async def test_a_slow_warm_up_is_given_up(
    session, endless_warm_ups, monkeypatch, caplog
):
    monkeypatch.setattr(session_module, "LONGEST_WARM_UP", 0.01)
    session.start()
    await asyncio.wait_for(session.warm_up_task, 1)
    await session.close()
    assert "The warm-up failed: TimeoutError()" in caplog.text
