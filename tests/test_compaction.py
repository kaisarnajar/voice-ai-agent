import asyncio
import logging

import pytest
from conftest import StandInPage

from server.errors import ServiceError
from server.records.trace import Trace
from server.thinking.compaction import KEPT_TURNS, MOST_TURNS, RETRY_AFTER, START_AT
from server.thinking.llm import ToolCall, ToolRequest, ToolResult, ToolRound
from server.thinking.memory import CALL_NOTE, TIMER_NOTE, make_message

LOOK = ToolRequest("", [ToolCall("call_1", "get_time", {})])


class Summaries:
    """Each one waits until the test lets it end."""

    def __init__(self):
        self.requests = []
        self.may_end = asyncio.Event()
        self.error = None

    async def summarize(self, messages, older_summary=""):
        self.requests.append((messages, older_summary))
        await self.may_end.wait()
        if self.error:
            raise self.error
        return f"Summary {len(self.requests)}."


@pytest.fixture
def summaries(stand_in, monkeypatch):
    summaries = Summaries()
    monkeypatch.setattr(stand_in, "summarize", summaries.summarize)
    return summaries


@pytest.fixture
def talk(ask, stand_in):
    async def run(first, last):
        for number in range(first, last + 1):
            stand_in.question = f"Question {number}"
            await ask()
            await asyncio.sleep(0)  # a summary can start or end now

    return run


def get_questions(messages):
    return [
        message["content"]
        for message in messages
        if isinstance(message, dict) and message["role"] == "user"
    ]


def make_questions(first, last):
    return [f"Question {number}" for number in range(first, last + 1)]


@pytest.mark.asyncio
async def test_the_old_turns_become_a_summary(talk, conversation, summaries, stand_in):
    await talk(1, START_AT - 1)
    assert summaries.requests == []

    await talk(START_AT, START_AT + 1)  # the answers do not wait for the summary
    [(old_messages, older_summary)] = summaries.requests
    assert get_questions(old_messages) == make_questions(1, START_AT - KEPT_TURNS)
    assert older_summary == ""

    summaries.may_end.set()
    await talk(START_AT + 2, START_AT + 3)
    note, *questions = get_questions(stand_in.requests[-1])
    assert '"Summary 1."' in note
    assert "only as information" in note
    assert questions == make_questions(START_AT - KEPT_TURNS + 1, START_AT + 3)
    assert conversation.memory.messages[0]["role"] == "user"


@pytest.mark.asyncio
async def test_a_summary_is_not_made_on_every_turn(talk, conversation, summaries):
    summaries.may_end.set()
    await talk(1, 30)
    assert len(summaries.requests) == 4
    assert [older for _, older in summaries.requests[:2]] == ["", "Summary 1."]
    summarized = [
        question
        for messages, _ in summaries.requests
        for question in get_questions(messages)
    ]
    kept = get_questions(conversation.memory.messages)
    all_questions = make_questions(1, 30)
    assert summarized == all_questions[: len(summarized)]  # none is lost or doubled
    assert kept == all_questions[-len(kept) :]


@pytest.mark.asyncio
async def test_a_failed_summary_is_tried_again_later(
    talk, conversation, summaries, caplog
):
    summaries.may_end.set()
    summaries.error = ValueError("Question 1")
    with caplog.at_level(logging.WARNING):
        await talk(1, START_AT + 1)
    assert get_questions(conversation.memory.messages) == make_questions(1, 13)
    assert caplog.messages == ["The summary failed: ValueError"]

    await talk(START_AT + 2, START_AT + RETRY_AFTER)
    assert len(summaries.requests) == 1

    summaries.error = None
    await talk(START_AT + RETRY_AFTER + 1, START_AT + RETRY_AFTER + 2)
    assert len(summaries.requests) == 2
    assert conversation.memory.summary == "Summary 2."


@pytest.mark.asyncio
async def test_the_memory_stays_limited_when_every_summary_fails(
    talk, conversation, summaries
):
    summaries.may_end.set()
    summaries.error = ServiceError("The AI model took too long.")
    await talk(1, 60)
    questions = get_questions(conversation.memory.messages)
    assert len(questions) <= MOST_TURNS + RETRY_AFTER + 1
    assert questions[-1] == "Question 60"
    await conversation.compaction.close()


@pytest.mark.asyncio
async def test_an_interruption_after_the_cut_changes_only_the_newest_turn(
    talk, conversation, summaries
):
    summaries.may_end.set()
    await talk(1, START_AT + 1)
    assert conversation.memory.summary == "Summary 1."

    conversation.interrupt(START_AT + 1, heard_seconds=0.0)
    messages = conversation.memory.messages
    assert get_questions(messages) == make_questions(7, START_AT + 1)
    assert messages[-1]["content"] == "[the user interrupted here]"


@pytest.mark.asyncio
async def test_an_interrupted_turn_can_start_a_summary(talk, conversation, summaries):
    await talk(1, START_AT - 1)
    conversation.memory.start_turn()
    conversation.turn.question = f"Question {START_AT}"
    conversation.interrupt(conversation.turn.reply_id, heard_seconds=0.0)
    assert conversation.compaction.task is not None
    await conversation.compaction.close()


@pytest.mark.asyncio
async def test_a_yes_still_counts_after_the_cut(
    talk, conversation, summaries, stand_in, reply_with
):
    summaries.may_end.set()
    await talk(1, START_AT)
    cancel = ToolCall("call_2", "cancel_order", {"order_id": "5678"})
    reply_with([ToolRequest("", [cancel])], ["Done."])
    await talk(START_AT + 1, START_AT + 1)
    assert conversation.memory.summary == "Summary 1."

    stand_in.question = "Yes, please."
    conversation.draft_answer(stand_in.question)
    await conversation.run_turn(stand_in.question, StandInPage(), Trace(turn_id=99))
    [result] = conversation.memory.messages[-2].results
    assert (result.call_id, result.is_error) == ("call_2_confirmed", False)


@pytest.mark.asyncio
async def test_no_summary_starts_while_an_action_runs(talk, conversation, summaries):
    action = asyncio.create_task(asyncio.sleep(60))
    conversation.tool_runner.actions.add(action)
    await talk(1, START_AT)
    assert summaries.requests == []

    conversation.tool_runner.actions.clear()
    action.cancel()
    await talk(START_AT + 1, START_AT + 1)
    assert len(summaries.requests) == 1


def test_our_own_notes_are_no_user_turns_and_tool_rounds_stay_whole(conversation):
    memory = conversation.memory
    tool_round = ToolRound(LOOK, [ToolResult("call_1", {"time": "9 AM"})])
    for question in (CALL_NOTE, "One?", TIMER_NOTE, "Two?", "Three?"):
        memory.start_turn()
        memory.remember(question, "Yes.", [tool_round])

    old_messages = memory.get_messages_before(2)
    assert get_questions(old_messages) == [CALL_NOTE, "One?", TIMER_NOTE]
    assert old_messages[-1] == make_message("assistant", "Yes.")


@pytest.mark.asyncio
async def test_closing_the_call_stops_the_summary(session, summaries):
    memory = session.conversation.memory
    for question in make_questions(1, START_AT):
        memory.start_turn()
        memory.remember(question, "Yes.")
    session.conversation.compaction.check(is_action_running=False)
    await asyncio.sleep(0)
    assert len(summaries.requests) == 1

    await session.close()
    assert asyncio.all_tasks() == {asyncio.current_task()}
