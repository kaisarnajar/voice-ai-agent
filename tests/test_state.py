from itertools import product

import pytest

from server.call.state import Action, Event, State, get_next

# Written out again on purpose: a wrong change in the rules must fail here.
EXPECTED = {
    (State.LISTENING, Event.SPEECH_STARTED): (State.USER_SPEAKING, Action.FOLLOW_USER),
    (State.LISTENING, Event.ANNOUNCEMENT): (State.AGENT_TURN, Action.ANNOUNCE),
    (State.USER_SPEAKING, Event.ANNOUNCEMENT): (State.AGENT_TURN, Action.ANNOUNCE),
    (State.USER_SPEAKING, Event.SPEECH_ENDED): (State.AGENT_TURN, Action.START_TURN),
    (State.USER_SPEAKING, Event.NOTHING_TO_ANSWER): (
        State.LISTENING,
        Action.LISTEN_AGAIN,
    ),
    (State.USER_SPEAKING, Event.HEARING_LOST): (State.LISTENING, Action.LISTEN_AGAIN),
    (State.AGENT_TURN, Event.INTERRUPTED): (
        State.USER_SPEAKING,
        Action.INTERRUPT_AGENT,
    ),
    (State.AGENT_TURN, Event.PLAYBACK_DONE): (State.LISTENING, Action.LISTEN_AGAIN),
    (State.AGENT_TURN, Event.PLAYBACK_DONE_WHILE_USER_SPEAKS): (
        State.USER_SPEAKING,
        Action.FOLLOW_USER,
    ),
    (State.AGENT_TURN, Event.TURN_FAILED): (State.LISTENING, Action.LISTEN_AGAIN),
}


@pytest.mark.parametrize(("state", "event"), list(product(State, Event)))
def test_every_state_with_every_event(state, event):
    nothing_changes = (state, None)
    expected = EXPECTED.get((state, event), nothing_changes)
    assert get_next(state, event) == expected


def test_a_conversation_with_two_questions():
    one_question = [
        (Event.SPEECH_STARTED, Action.FOLLOW_USER),
        (Event.SPEECH_ENDED, Action.START_TURN),
        (Event.SPEECH_STARTED, None),  # the agent hears its own voice
        (Event.SPEECH_ENDED, None),
        (Event.PLAYBACK_DONE, Action.LISTEN_AGAIN),
    ]
    state = State.LISTENING
    for event, expected_action in one_question * 2:
        state, action = get_next(state, event)
        assert action == expected_action
    assert state == State.LISTENING
