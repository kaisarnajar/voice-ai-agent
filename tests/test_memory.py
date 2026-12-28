from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from server.thinking.llm import ToolRequest, ToolResult, ToolRound
from server.thinking.memory import ConversationMemory
from server.thinking.prompts import VOICE_PROMPT

EVENING = datetime(2026, 12, 27, 23, 50, tzinfo=ZoneInfo("Asia/Kolkata"))
TODAY = (
    "Today is Sunday, 27 December 2026. The time zone of the user is IST (UTC+05:30)."
)


@pytest.fixture
def memory():
    return ConversationMemory(clock=lambda: EVENING)


def user(text):
    return {"role": "user", "content": text}


def agent(text):
    return {"role": "assistant", "content": text}


def test_the_first_request_has_the_prompt_and_the_question(memory):
    memory.start_turn()
    request = memory.build_request("Hello?")
    assert request.instructions == [VOICE_PROMPT, TODAY]
    assert request.messages == [user("Hello?")]


def test_after_midnight_the_date_is_the_next_day():
    times = [EVENING, EVENING.replace(day=28, hour=0)]
    memory = ConversationMemory(clock=lambda: times.pop(0))
    assert "Sunday, 27 December" in memory.build_request("One?").instructions[1]
    assert "Monday, 28 December" in memory.build_request("Two?").instructions[1]


def test_the_real_clock_knows_its_time_zone():
    assert "(UTC" in ConversationMemory().build_request("One?").instructions[1]


def test_the_prompt_stays_the_same_in_every_turn(memory):
    for question in ["One?", "Two?", "Three?"]:
        memory.start_turn()
        assert memory.build_request(question).instructions == [VOICE_PROMPT, TODAY]
        memory.remember(question, "Yes.")


def test_earlier_turns_come_before_the_new_question(memory):
    memory.start_turn()
    memory.remember("One?", "Yes.")
    memory.start_turn()
    memory.remember("Two?", "No.")

    memory.start_turn()
    assert memory.build_request("Three?").messages == [
        user("One?"),
        agent("Yes."),
        user("Two?"),
        agent("No."),
        user("Three?"),
    ]


def test_a_failed_turn_leaves_nothing_behind(memory):
    memory.start_turn()
    memory.build_request("One?")  # no answer follows

    memory.start_turn()
    assert memory.build_request("Two?").messages == [user("Two?")]


def test_an_interruption_replaces_the_whole_answer(memory):
    memory.start_turn()
    memory.remember("One?", "Yes.")
    memory.start_turn()
    memory.remember("Two?", "A long answer.")
    memory.remember("Two?", "A long…")
    assert memory.messages == [
        user("One?"),
        agent("Yes."),
        user("Two?"),
        agent("A long…"),
    ]


def test_a_draft_request_is_the_same_as_the_request_of_its_turn(memory):
    memory.start_turn()
    memory.remember("One?", "Yes.")
    draft_request = memory.build_draft_request("Two?")
    assert memory.earlier_messages == []  # the first turn is still the newest one

    memory.start_turn()
    assert memory.build_request("Two?") == draft_request


def test_a_late_tool_result_does_not_change_a_draft_request(memory):
    results = [ToolResult("call_1", {"status": "running"})]
    memory.start_turn()
    memory.remember("Go!", "Okay.", [ToolRound(ToolRequest("", []), results)])
    draft_request = memory.build_draft_request("Two?")

    results[0] = ToolResult("call_1", {"status": "done"})
    memory.start_turn()
    assert memory.build_request("Two?") != draft_request
