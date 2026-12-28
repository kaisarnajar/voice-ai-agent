import asyncio

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from voice import QUESTION

from server.call.playback_clock import PlaybackClock
from server.call.session import Session
from server.call.state import State
from server.main import app
from server.speaking.spoken_answer import INTERRUPTED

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

    async def stream_reply(request):
        stand_in.requests.append(request.messages)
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
    assert session.conversation.memory.messages == remembered


@pytest.mark.asyncio
async def test_a_completely_written_answer_is_cut_too(ask_out_loud, session):
    await ask_out_loud(wait_for="turn_done")
    assert session.conversation.memory.messages == [USER, agent("Answer to: Hello?")]

    await session.stop(heard_seconds=0.4)
    assert session.conversation.memory.messages == [
        USER,
        agent(f"Answer… {INTERRUPTED}"),
    ]


@pytest.mark.asyncio
async def test_a_stop_before_the_first_sound(ask_out_loud, session, stand_in):
    stand_in.is_silent = True
    await ask_out_loud(wait_for="question")
    await session.stop(heard_seconds=0)
    assert session.conversation.memory.messages == [USER, agent(INTERRUPTED)]


@pytest.mark.asyncio
async def test_a_stop_after_the_answer_changes_nothing(ask_out_loud, session):
    await ask_out_loud(wait_for="turn_done")
    await session.finish_playback(1)
    await session.stop(heard_seconds=0)
    assert session.conversation.memory.messages == [USER, agent("Answer to: Hello?")]


@pytest.mark.asyncio
async def test_a_turn_that_has_not_begun_keeps_the_last_one(ask_out_loud, session):
    await ask_out_loud(wait_for="turn_done")
    session.start_turn("Next?")  # its task has not run yet
    assert session.state is State.AGENT_TURN
    await session.stop(heard_seconds=0)
    assert session.conversation.memory.messages == [USER, agent("Answer to: Hello?")]


@pytest.mark.asyncio
async def test_the_next_question_sees_only_the_heard_part(
    ask_out_loud, session, stand_in
):
    await ask_out_loud(wait_for="turn_done")
    await session.stop(heard_seconds=0.4)
    await ask_out_loud(wait_for="turn_done")
    assert stand_in.requests[1] == [USER, agent(f"Answer… {INTERRUPTED}"), USER]


@pytest.fixture
def interruption(session):
    tasks = []

    def begin():
        tasks.append(asyncio.create_task(session.interrupt()))
        return tasks[-1]

    return begin


@pytest.mark.asyncio
async def test_the_browser_says_how_much_was_heard(
    ask_out_loud, session, browser, interruption
):
    await ask_out_loud(wait_for="turn_done")
    task = interruption()
    question = await browser.wait_for("stop_playback")
    assert question == {"type": "stop_playback", "reply_id": 1}

    session.receive_heard_seconds(1, 0.4)
    session.receive_heard_seconds(1, 0.9)  # the second one is ignored
    await task
    heard = [USER, agent(f"Answer… {INTERRUPTED}")]
    assert session.conversation.memory.messages == heard

    session.receive_heard_seconds(1, 0.9)  # and a late one too
    assert session.conversation.memory.messages == heard


@pytest.mark.asyncio
async def test_a_silent_browser_does_not_block_us(
    ask_out_loud, session, interruption, monkeypatch
):
    monkeypatch.setattr("server.call.session.LONGEST_WAIT_FOR_BROWSER", 0.02)
    await ask_out_loud(wait_for="turn_done")
    monkeypatch.setattr(session.page.playback_clock, "read", lambda: 0.4)

    await asyncio.wait_for(interruption(), timeout=1)
    remembered = [USER, agent(f"Answer… {INTERRUPTED}")]
    assert session.conversation.memory.messages == remembered


@pytest.mark.asyncio
async def test_a_report_about_an_old_reply_does_not_count(
    ask_out_loud, session, browser, interruption
):
    await ask_out_loud(wait_for="turn_done")
    task = interruption()
    await browser.wait_for("stop_playback")
    session.receive_heard_seconds(0, 0.9)
    session.receive_heard_seconds(1, 0.4)
    await task
    remembered = [USER, agent(f"Answer… {INTERRUPTED}")]
    assert session.conversation.memory.messages == remembered


@pytest.mark.asyncio
async def test_before_the_first_sound_there_is_nothing_to_ask(
    ask_out_loud, session, browser, stand_in, interruption
):
    stand_in.is_silent = True
    await ask_out_loud(wait_for="question")
    await interruption()
    assert session.conversation.memory.messages == [USER, agent(INTERRUPTED)]
    assert "stop_playback" not in [message["type"] for message in browser.messages]


def test_the_estimate_leaves_out_the_pauses():
    now = 100.0
    clock = PlaybackClock(lambda: now)
    assert clock.read() == 0

    clock.start()
    clock.add_sound(60)
    now += 2
    assert clock.read() == 2
    clock.pause()
    now += 10
    assert clock.read() == 2
    clock.resume()
    now += 1
    clock.resume()  # it is running already
    assert clock.read() == 3

    clock.start()  # the next reply
    assert clock.read() == 0


def test_the_estimate_waits_while_there_is_no_new_sound():
    now = 100.0
    clock = PlaybackClock(lambda: now)
    clock.start()
    clock.add_sound(1)
    now += 6  # one second of voice, and then a slow lookup
    assert clock.read() == 1

    clock.add_sound(3)
    assert clock.read() == 1
    assert clock.read_seconds_left() == 3
    now += 2
    assert clock.read() == 3
    assert clock.read_seconds_left() == 1
    now += 2
    assert clock.read() == 4


def test_new_sound_does_not_end_a_pause():
    now = 100.0
    clock = PlaybackClock(lambda: now)
    clock.start()
    clock.add_sound(5)
    now += 2
    clock.pause()
    clock.add_sound(5)
    now += 3
    assert clock.read() == 2
    clock.resume()
    now += 1
    assert clock.read() == 3


def test_a_real_connection_waits_for_the_report(monkeypatch):
    sessions = []
    normal_start = Session.start

    def start(session):
        sessions.append(session)
        normal_start(session)

    monkeypatch.setattr(Session, "start", start)
    with TestClient(app).websocket_connect("/ws") as ws:
        ws.send_json({"type": "start"})
        for frame in QUESTION:
            ws.send_bytes(frame)
        read_until(ws, "turn_done")

        waiting = ws.portal.start_task_soon(sessions[0].interrupt)
        read_until(ws, "stop_playback")
        ws.send_json({"type": "playback_stopped", "reply_id": 1, "heard_seconds": 0.4})
        waiting.result(timeout=1)
    remembered = [USER, agent(f"Answer… {INTERRUPTED}")]
    assert sessions[0].conversation.memory.messages == remembered


def read_until(ws, message_type):
    while f'"type":"{message_type}"' not in ws.receive().get("text", ""):
        pass
