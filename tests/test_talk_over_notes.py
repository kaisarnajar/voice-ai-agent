import asyncio
import math

import pytest
import pytest_asyncio
from test_barge_in import (
    QUESTION,
    TWO_SENTENCES,
    say,
    say_everything,
    set_heard_seconds,
)
from test_pause import cut_speech, make_long_voice, make_silence, talk_over
from traces import read_traces
from voice import QUESTION as SPOKEN_QUESTION

from server.hearing.flux import TurnChange


@pytest_asyncio.fixture
async def speaking_session(session, browser, reply_with, monkeypatch):
    """The agent says TWO_SENTENCES, and 0.9 s of them were heard."""
    monkeypatch.setattr("server.call.session.LONGEST_WAIT_FOR_BROWSER", 0.01)
    reply_with([TWO_SENTENCES], ["Venus is hot."])
    await say_everything(session, "Hello.")
    await browser.wait_for("turn_done")
    set_heard_seconds(session, 0.9, monkeypatch)
    return session


async def close_and_read(session):
    """The trace of the first turn."""
    await session.close()
    [trace] = [trace for trace in read_traces() if trace["turn"] == 1]
    return trace


def get_reasons(trace):
    return [(note["decision"], note["reason"]) for note in trace["talk_overs"]]


@pytest.mark.asyncio
async def test_okay_is_a_false_interruption(speaking_session):
    await talk_over(speaking_session, cut_speech(600))
    await say(speaking_session, "Okay", TurnChange.STARTED)
    await talk_over(speaking_session, make_silence(1000))
    await say(speaking_session, "Okay.", TurnChange.ENDED)
    await speaking_session.finish_playback(1)

    trace = await close_and_read(speaking_session)
    assert get_reasons(trace) == [("went_on", "listening_sound")]
    assert trace["false_interruptions"] == 1
    assert trace["status"] == "done"
    assert trace["heard_seconds"] is None
    assert "Okay" not in str(trace)


@pytest.mark.asyncio
async def test_a_real_interruption_has_everything(speaking_session):
    await talk_over(speaking_session, cut_speech(600))
    await say_everything(speaking_session, "What", "What about")

    trace = await close_and_read(speaking_session)
    [note] = trace["talk_overs"]
    assert (note["decision"], note["reason"]) == ("interrupted", "new_words")
    assert 0 <= note["paused"] <= note["decided"]
    assert trace["heard_seconds"] == 0.9
    assert trace["false_interruptions"] == 0


@pytest.mark.asyncio
async def test_an_answer_to_the_agents_question(speaking_session, monkeypatch):
    set_heard_seconds(speaking_session, 1.5, monkeypatch)
    await say(speaking_session, "Yes", TurnChange.STARTED)
    await say(speaking_session, "Yes, please.")

    trace = await close_and_read(speaking_session)
    assert get_reasons(trace) == [("interrupted", "answer")]
    assert trace["heard_seconds"] == 1.5  # and not infinity


@pytest.mark.asyncio
async def test_noise_has_no_words(speaking_session):
    await talk_over(speaking_session, cut_speech(600) + make_silence(1000))
    trace = await close_and_read(speaking_session)
    assert get_reasons(trace) == [("went_on", "no_words")]
    assert trace["false_interruptions"] == 1


@pytest.mark.asyncio
async def test_the_longest_pause(speaking_session):
    await talk_over(speaking_session, cut_speech(600) + make_long_voice(4000))
    trace = await close_and_read(speaking_session)
    assert get_reasons(trace) == [("went_on", "longest_pause")]


@pytest.mark.asyncio
async def test_an_echo_and_then_the_user(speaking_session):
    await talk_over(speaking_session, cut_speech(600))
    await say(speaking_session, "Mars is red.", TurnChange.STARTED)
    await say(speaking_session, "Mars is red. What about Venus?")

    trace = await close_and_read(speaking_session)
    assert get_reasons(trace) == [("went_on", "echo"), ("interrupted", "new_words")]
    assert trace["talk_overs"][1]["paused"] is None
    assert trace["false_interruptions"] == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("text", "expected", "false_interruptions"),
    [
        ("Okay.", ("went_on", "listening_sound"), 1),
        ("Why?", ("interrupted", "new_words"), 0),
    ],
)
async def test_words_that_come_after_the_agent_went_on(
    speaking_session, text, expected, false_interruptions
):
    await talk_over(speaking_session, cut_speech(600) + make_silence(1000))
    await say(speaking_session, text, TurnChange.STARTED)
    await say(speaking_session, text, TurnChange.ENDED)

    trace = await close_and_read(speaking_session)
    assert get_reasons(trace) == [expected]
    assert trace["talk_overs"][0]["paused"] is not None
    assert trace["false_interruptions"] == false_interruptions


@pytest.mark.asyncio
async def test_an_old_noise_does_not_belong_to_new_words(speaking_session, monkeypatch):
    monkeypatch.setattr("server.hearing.talk_over_notes.WORDS_COME_AFTER_MS", -1)
    await talk_over(speaking_session, cut_speech(600) + make_silence(1000))
    await say(speaking_session, QUESTION, TurnChange.STARTED)

    trace = await close_and_read(speaking_session)
    assert get_reasons(trace) == [("went_on", "no_words"), ("interrupted", "new_words")]


@pytest.mark.asyncio
async def test_okay_without_a_pause_is_not_a_false_interruption(speaking_session):
    await say_everything(speaking_session, "Okay", "Okay.")
    trace = await close_and_read(speaking_session)
    assert get_reasons(trace) == [("went_on", "listening_sound")]
    assert trace["talk_overs"][0]["paused"] is None
    assert trace["false_interruptions"] == 0


@pytest.mark.asyncio
async def test_a_stop_during_a_pause(speaking_session):
    await talk_over(speaking_session, cut_speech(600))
    await speaking_session.stop(heard_seconds=0.7)

    trace = await close_and_read(speaking_session)
    assert (trace["status"], trace["heard_seconds"]) == ("stopped", 0.7)
    assert trace["talk_overs"][0]["paused"] is not None
    assert get_reasons(trace) == [(None, None)]
    assert trace["false_interruptions"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("seconds", [math.inf, math.nan])
async def test_impossible_heard_seconds_are_not_saved(speaking_session, seconds):
    await speaking_session.stop(heard_seconds=seconds)
    trace = await close_and_read(speaking_session)
    assert trace["heard_seconds"] is None


@pytest.mark.asyncio
async def test_a_closed_page_while_the_answer_plays(speaking_session):
    trace = await close_and_read(speaking_session)
    assert (trace["status"], trace["heard_seconds"]) == ("stopped", 0.9)


async def stop(session):
    await session.stop(heard_seconds=0.6)


async def report_heard_seconds(session):
    session.receive_heard_seconds(1, 0.4)
    await asyncio.sleep(0.01)


async def finish_playback(session):
    await session.finish_playback(1)


async def start_next_turn(session):
    session.start_turn("Next?")
    await session.finish_playback(2)


async def make_a_late_sound(session):
    await talk_over(session, cut_speech(600) + make_silence(1000))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("act", "heard_seconds"),
    [
        (stop, 0.9),
        (report_heard_seconds, 0.4),
        (finish_playback, 0.9),
        (start_next_turn, 0.9),
        (make_a_late_sound, 0.9),
    ],
)
async def test_what_happens_while_we_wait_for_the_heard_seconds(
    speaking_session, browser, stand_in, monkeypatch, act, heard_seconds
):
    monkeypatch.setattr("server.call.session.LONGEST_WAIT_FOR_BROWSER", 0.3)
    stand_in.question = QUESTION
    speaking_session.start()  # so that the words come from Flux, as in a real call
    for frame in SPOKEN_QUESTION:
        speaking_session.add_audio(frame)
    await browser.wait_for("stop_playback")
    await act(speaking_session)

    trace = await close_and_read(speaking_session)
    assert trace["status"] == "interrupted"
    assert trace["heard_seconds"] == heard_seconds
    assert get_reasons(trace) == [("interrupted", "new_words")]
