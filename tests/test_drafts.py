import asyncio

import pytest
from test_barge_in import say
from traces import read_traces

from server.errors import ServiceError
from server.hearing.flux import TurnChange
from server.thinking.llm import ToolCall, ToolRequest
from server.tools.registry import Tool, ToolRegistry

QUESTION = "What about Mars?"
ERROR = ServiceError("Too slow.")
WAIT = object()  # the model says nothing more
CANCEL = ToolRequest("", [ToolCall("call_1", "cancel", {})])


class Model:
    """Each list is one answer."""

    def __init__(self):
        self.answers = []
        self.requests = []
        self.open_streams = 0

    async def stream_reply(self, request):
        self.requests.append(request.messages[-1])
        self.open_streams += 1
        try:
            for piece in self.answers.pop(0):
                if piece is WAIT:
                    await asyncio.sleep(60)
                if isinstance(piece, Exception):
                    raise piece
                yield piece
        finally:
            self.open_streams -= 1


@pytest.fixture
def model(stand_in, monkeypatch):
    model = Model()
    monkeypatch.setattr(stand_in, "stream_reply", model.stream_reply)
    return model


@pytest.fixture
def cancelled(session):
    """One item for each time that the tool has really run."""
    runs = []

    async def cancel():
        runs.append("order")
        return {"status": "cancelled"}

    def make_question():
        return "Shall I cancel it?"

    tool = Tool(
        "cancel", "Cancel.", {}, cancel, only_reads=False, make_question=make_question
    )
    session.conversation.tool_runner.registry = ToolRegistry([tool])
    return runs


async def draft(session, text=QUESTION):
    await say(session, text, TurnChange.STARTED)
    await say(session, text, TurnChange.PROBABLY_ENDED)
    await asyncio.sleep(0.01)


async def finish(session, browser, text=QUESTION, last_message="turn_done"):
    await say(session, text, TurnChange.ENDED)
    await browser.wait_for(last_message)


async def close_and_read(session):
    await session.close()
    assert asyncio.all_tasks() == {asyncio.current_task()}
    return read_traces()


@pytest.mark.asyncio
async def test_the_draft_becomes_the_answer(session, browser, model):
    model.answers = [["Mars is ", "red."]]
    await draft(session)
    await say(session, QUESTION)
    await say(session, QUESTION, TurnChange.PROBABLY_ENDED)
    assert "sentence" not in [message["type"] for message in browser.messages]

    await finish(session, browser)
    sentences = [m["text"] for m in browser.messages if m["type"] == "sentence"]
    assert sentences == ["Mars is red."]
    assert len(model.requests) == 1

    [trace] = await close_and_read(session)
    assert (trace["used_draft"], trace["dropped_drafts"]) == (True, 0)
    assert trace["marks"]["first_words"] >= 0


@pytest.mark.asyncio
async def test_other_words_need_a_new_request(session, browser, model):
    model.answers = [["What?", WAIT], ["And?", WAIT], ["Mars is red."]]
    await draft(session, "What about")
    await say(session, "What about --", TurnChange.RESUMED)
    await say(session, "What about --", TurnChange.PROBABLY_ENDED)
    await asyncio.sleep(0.01)
    await finish(session, browser)
    assert model.requests[-1]["content"] == QUESTION
    assert model.open_streams == 0

    [trace] = await close_and_read(session)
    assert (trace["used_draft"], trace["dropped_drafts"]) == (False, 2)


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", [[WAIT], ["Mars is", WAIT]])
@pytest.mark.parametrize(
    "leave",
    [
        lambda session: say(session, QUESTION, TurnChange.RESUMED),
        lambda session: say(session, "And", TurnChange.STARTED),
        lambda session: say(session, "", TurnChange.ENDED),
        lambda session: session.drop_question(),
        lambda session: session.stop(heard_seconds=0),
        lambda session: session.close(),
    ],
    ids=["resumed", "new speech", "no question", "reconnect", "stop", "close"],
)
async def test_every_exit_closes_the_draft(session, model, answer, leave):
    model.answers = [answer]
    await draft(session)
    assert model.open_streams == 1
    await leave(session)
    await asyncio.sleep(0.01)
    assert model.open_streams == 0
    await session.close()
    assert asyncio.all_tasks() == {asyncio.current_task()}


@pytest.mark.asyncio
@pytest.mark.parametrize("has_draft", [True, False])
async def test_an_interrupted_turn_closes_its_request(
    session, browser, model, has_draft
):
    model.answers = [["Mars is red. ", WAIT]]
    if has_draft:
        await draft(session)
    else:
        await say(session, QUESTION, TurnChange.STARTED)
    await finish(session, browser, last_message="sentence")
    await say(session, "Stop, what about Venus?", TurnChange.STARTED)
    await asyncio.sleep(0.01)
    assert model.open_streams == 0
    [trace] = await close_and_read(session)
    assert (trace["status"], trace["used_draft"]) == ("interrupted", has_draft)


@pytest.mark.asyncio
async def test_a_failed_draft_still_gives_a_normal_answer(session, browser, model):
    model.answers = [[ERROR], ["Mars is red."]]
    await draft(session)
    await finish(session, browser)
    assert "turn_failed" not in [message["type"] for message in browser.messages]
    assert len(model.requests) == 2

    [trace] = await close_and_read(session)
    assert (trace["used_draft"], trace["dropped_drafts"]) == (False, 1)


@pytest.mark.asyncio
async def test_a_draft_that_fails_after_its_first_words(session, browser, model):
    model.answers = [["Mars is red. ", ERROR]]
    await draft(session)
    await finish(session, browser, last_message="turn_failed")
    assert len(model.requests) == 1
    await close_and_read(session)


@pytest.mark.asyncio
async def test_no_draft_over_the_agent_or_for_an_echo(session, browser, model):
    model.answers = [["Mars is red."]]
    await draft(session)
    await finish(session, browser)
    await draft(session, "Okay.")
    await draft(session, "Mars is red.")
    assert len(model.requests) == 1
    await session.close()


@pytest.mark.asyncio
async def test_an_action_runs_once_and_only_after_a_yes(
    session, browser, model, cancelled
):
    model.answers = [[CANCEL], ["Your order is cancelled."]]
    await draft(session, "Cancel my order.")
    assert session.conversation.tool_runner.confirmation.waiting_call is None
    await finish(session, browser, "Cancel my order.")
    await session.finish_playback(1)
    browser.messages.clear()

    await draft(session, "Yes, please.")
    assert len(model.requests) == 1  # a draft would not know the result
    assert cancelled == []
    await finish(session, browser, "Yes, please.")
    assert cancelled == ["order"]
    assert session.conversation.turn.answer.sentences == ["Your order is cancelled."]
    await close_and_read(session)
