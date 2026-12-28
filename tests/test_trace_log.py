import time
from datetime import datetime

import pytest
import pytest_asyncio
from traces import read_traces
from voice import QUESTION

from server.errors import ServiceError
from server.hearing.flux import FluxEvent, TurnChange
from server.records.trace import Trace
from server.records.trace_log import TraceLog


@pytest_asyncio.fixture
async def ask_out_loud(session, browser):
    async def run(wait_for="turn_done"):
        browser.messages.clear()
        session.start()
        for frame in QUESTION:
            session.add_audio(frame)
        await browser.wait_for(wait_for)

    return run


@pytest.mark.asyncio
async def test_a_turn_is_done_when_its_sound_has_played(ask_out_loud, session):
    await ask_out_loud()
    session.note_sound_start(reply_id=1, seconds_from_now=0.5)
    await session.finish_playback(1)
    await session.close()

    [trace] = read_traces()
    assert trace["turn"] == 1
    assert trace["status"] == "done"
    assert trace["call"] == session.trace_log.call_id
    assert datetime.fromisoformat(trace["time"]).tzinfo
    assert trace["marks"]["browser_audio"] >= 500
    assert "tts_done" in trace["marks"]


@pytest.mark.asyncio
async def test_an_interruption_while_the_last_sound_plays(ask_out_loud, session):
    await ask_out_loud()
    await session.interrupt()
    await session.finish_playback(1)  # this report comes too late
    await session.close()

    assert [trace["status"] for trace in read_traces()] == ["interrupted"]


@pytest.mark.asyncio
async def test_stop_and_then_a_new_question(ask_out_loud, session):
    await ask_out_loud()
    await session.stop(heard_seconds=0)
    await ask_out_loud()
    await session.finish_playback(2)
    await session.close()

    traces = read_traces()
    assert [trace["turn"] for trace in traces] == [1, 2]
    assert [trace["status"] for trace in traces] == ["stopped", "done"]
    assert traces[0]["call"] == traces[1]["call"]


@pytest.mark.asyncio
async def test_a_failed_turn(ask_out_loud, session, stand_in):
    stand_in.speak_error = ServiceError("Deepgram took too long.")
    await ask_out_loud(wait_for="turn_failed")
    await session.close()

    assert [trace["status"] for trace in read_traces()] == ["failed"]


@pytest.mark.asyncio
async def test_a_turn_that_never_began(session):
    session.start_turn("Hello?")
    await session.stop(heard_seconds=0)
    await session.close()

    assert [trace["status"] for trace in read_traces()] == ["stopped"]


@pytest.mark.asyncio
async def test_a_reminder_has_a_trace_too(session, browser):
    await session.announce("Time is up: tea.")
    await browser.wait_for("turn_done")
    await session.finish_playback(1)
    await session.close()

    [trace] = read_traces()
    assert trace["status"] == "done"
    assert "end_noticed" not in trace["marks"]


@pytest.mark.asyncio
async def test_only_a_question_has_word_confidence(session, browser):
    await session.follow_speech(FluxEvent(TurnChange.STARTED, "Set", [0.4]))
    await session.follow_speech(FluxEvent(TurnChange.ENDED, "Get tea.", [0.71, 0.98]))
    await browser.wait_for("turn_done")
    await session.finish_playback(1)
    browser.messages.clear()
    await session.announce("Time is up: tea.")
    await browser.wait_for("turn_done")
    await session.close()

    traces = read_traces()
    assert [trace["word_confidence"] for trace in traces] == [[0.71, 0.98], []]
    assert "Get" not in str(traces)


@pytest.mark.asyncio
@pytest.mark.parametrize("seconds", [-1, 1000, float("nan"), float("inf")])
async def test_an_impossible_time_from_the_browser_is_ignored(
    ask_out_loud, session, seconds
):
    await ask_out_loud()
    session.note_sound_start(reply_id=1, seconds_from_now=seconds)
    await session.close()

    [trace] = read_traces()
    assert "browser_audio" not in trace["marks"]


@pytest.mark.asyncio
async def test_a_late_time_does_not_change_the_next_turn(ask_out_loud, session):
    await ask_out_loud()
    await session.stop(heard_seconds=0)
    await ask_out_loud()
    session.note_sound_start(reply_id=1, seconds_from_now=0.1)
    await session.close()

    assert all("browser_audio" not in trace["marks"] for trace in read_traces())


@pytest.mark.asyncio
async def test_a_slow_disk_does_not_stop_the_sound(monkeypatch):
    log = TraceLog()
    normal_write = log.write

    def write_slowly(line):
        time.sleep(0.2)
        normal_write(line)

    monkeypatch.setattr(log, "write", write_slowly)
    start = time.perf_counter()
    for turn_id in (1, 2):
        log.start_turn(Trace(turn_id))
        log.end_turn(turn_id, "done")
    assert time.perf_counter() - start < 0.1

    await log.close()
    assert [trace["turn"] for trace in read_traces()] == [1, 2]


@pytest.mark.asyncio
async def test_a_full_disk_is_only_a_warning(tmp_path, caplog):
    log = TraceLog(tmp_path / "no such folder" / "traces.jsonl")
    log.start_turn(Trace(1))
    log.end_turn(1, "done")
    await log.close()
    assert "Cannot save a trace" in caplog.text
