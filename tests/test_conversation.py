import pytest

from server.conversation import ConversationMemory
from server.prompts import VOICE_PROMPT

PROMPT = {"type": "text", "text": VOICE_PROMPT}


@pytest.fixture
def memory():
    return ConversationMemory()


def user(text):
    return {"role": "user", "content": text}


def agent(text):
    return {"role": "assistant", "content": text}


def test_the_first_request_has_the_prompt_and_the_question(memory):
    memory.start_turn()
    request = memory.build_request("Hello?")
    assert request.system == [PROMPT]
    assert request.messages == [user("Hello?")]


def test_the_facts_come_after_the_prompt(memory):
    memory.facts = ["Today is Monday.", "The user is in Delhi."]
    request = memory.build_request("Hello?")
    facts = {"type": "text", "text": "Today is Monday.\nThe user is in Delhi."}
    assert request.system == [PROMPT, facts]


def test_the_prompt_stays_the_same_in_every_turn(memory):
    for question in ["One?", "Two?", "Three?"]:
        memory.start_turn()
        assert memory.build_request(question).system == [PROMPT]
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
