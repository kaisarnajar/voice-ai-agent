import json
from contextlib import asynccontextmanager

import pytest
from local_deepgram import connect_to, wait_until

from server.call.state import State
from server.hearing.flux import FluxSpeechToText

FRAMES = [bytes([number]) * 640 for number in range(4)]  # one chunk for Flux


def make_turn_info(event, text):
    return json.dumps({"type": "TurnInfo", "event": event, "transcript": text})


async def break_in_a_question(ws):
    await ws.send(make_turn_info("StartOfTurn", "My order"))


async def break_in_a_listening_sound(ws):
    await ws.send(make_turn_info("StartOfTurn", "Okay"))


async def break_at_once(ws):
    pass


async def answer_the_sound(ws):
    assert await ws.recv() == b"".join(FRAMES)
    await ws.send(make_turn_info("StartOfTurn", "Hello"))
    await ws.send(make_turn_info("EndOfTurn", "Hello?"))
    await ws.wait_closed()


@asynccontextmanager
async def start_session(session, monkeypatch, connections):
    waiting = list(connections)  # each new connection does the next thing

    async def pretend_flux(ws):
        await waiting.pop(0)(ws)

    async with connect_to(pretend_flux, monkeypatch) as deepgram:
        session.listener.flux = FluxSpeechToText("test-model", 0.7, 0.4, deepgram)
        session.start()
        yield waiting
        await session.close()


def get_types(browser):
    return [message["type"] for message in browser.messages]


@pytest.mark.asyncio
async def test_after_a_break_the_next_question_works(session, browser, monkeypatch):
    connections = [break_in_a_question, answer_the_sound]
    async with start_session(session, monkeypatch, connections):
        await browser.wait_for("live_text")
        await wait_until(lambda: session.state is State.LISTENING)
        for frame in FRAMES:
            session.add_audio(frame)  # it waits until the new connection is open

        question = await browser.wait_for("question")
        assert question["text"] == "Hello?"
        await browser.wait_for("turn_done")
        assert "turn_failed" not in get_types(browser)


@pytest.mark.asyncio
async def test_every_break_gets_a_new_try(session, browser, monkeypatch):
    connections = [break_in_a_question] * 3 + [answer_the_sound]
    async with start_session(session, monkeypatch, connections) as waiting:
        await wait_until(lambda: not waiting)
        assert "turn_failed" not in get_types(browser)


@pytest.mark.asyncio
async def test_when_the_second_try_fails_the_user_is_told(
    session, browser, monkeypatch
):
    connections = [break_in_a_question, break_at_once]
    async with start_session(session, monkeypatch, connections) as waiting:
        problem = await browser.wait_for("turn_failed")
        assert problem["message"] == (
            "We lost the connection to Deepgram. Press Stop, and then Start."
        )
        assert waiting == []
        assert session.state is State.LISTENING

        for frame in FRAMES:
            session.add_audio(frame)
        assert session.listener.frames.empty()  # nobody would ever read them


@pytest.mark.asyncio
async def test_when_the_first_connection_fails_there_is_no_second_try(
    session, browser, monkeypatch
):
    connections = [break_at_once, answer_the_sound]
    async with start_session(session, monkeypatch, connections) as waiting:
        await browser.wait_for("turn_failed")
        assert waiting == [answer_the_sound]


@pytest.mark.asyncio
async def test_a_break_does_not_stop_the_answer(session, browser, monkeypatch):
    session.state = State.AGENT_TURN
    connections = [break_in_a_listening_sound, answer_the_sound]
    async with start_session(session, monkeypatch, connections) as waiting:
        await wait_until(lambda: not waiting)
        assert session.state is State.AGENT_TURN
        assert browser.messages == []


@pytest.mark.asyncio
async def test_a_mistake_in_our_code_is_not_tried_again(session, browser, monkeypatch):
    async def fail(event):
        raise KeyError("secret detail")

    session.listener.on_event = fail
    connections = [break_in_a_question, answer_the_sound]
    async with start_session(session, monkeypatch, connections) as waiting:
        problem = await browser.wait_for("turn_failed")
        assert problem["message"].startswith("Something went wrong on the server.")
        assert waiting == [answer_the_sound]
