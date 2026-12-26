"""The rules of the conversation: whose turn it is, and what happens next.

There is no sound and no internet here, so every rule is easy to test.
"""

from enum import Enum, auto


class State(Enum):
    LISTENING = auto()  # nobody is talking
    USER_SPEAKING = auto()
    AGENT_TURN = auto()  # the agent thinks and speaks


class Event(Enum):
    SPEECH_STARTED = auto()
    SPEECH_ENDED = auto()
    PLAYBACK_DONE = auto()  # the user has heard the whole answer
    TURN_FAILED = auto()  # an error, or we did not understand a word


class Action(Enum):
    START_TURN = auto()  # turn the user's words into text while they talk
    FINISH_SPEECH = auto()  # the question is complete, so answer it
    LISTEN_AGAIN = auto()  # wait for the next question


RULES = {
    (State.LISTENING, Event.SPEECH_STARTED): (State.USER_SPEAKING, Action.START_TURN),
    (State.USER_SPEAKING, Event.SPEECH_ENDED): (State.AGENT_TURN, Action.FINISH_SPEECH),
    (State.AGENT_TURN, Event.PLAYBACK_DONE): (State.LISTENING, Action.LISTEN_AGAIN),
    (State.AGENT_TURN, Event.TURN_FAILED): (State.LISTENING, Action.LISTEN_AGAIN),
}


def get_next(state: State, event: Event) -> tuple[State, Action | None]:
    """Returns the next state, and what to do now.

    Without a rule, nothing changes. For example, the agent does not react when
    somebody talks during its turn.
    """
    return RULES.get((state, event), (state, None))
