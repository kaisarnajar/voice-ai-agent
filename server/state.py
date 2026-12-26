from enum import Enum, auto


class State(Enum):
    LISTENING = auto()
    USER_SPEAKING = auto()
    AGENT_TURN = auto()


class Event(Enum):
    SPEECH_STARTED = auto()
    SPEECH_ENDED = auto()
    PLAYBACK_DONE = auto()
    TURN_FAILED = auto()


class Action(Enum):
    START_TURN = auto()
    FINISH_SPEECH = auto()
    LISTEN_AGAIN = auto()


RULES = {
    (State.LISTENING, Event.SPEECH_STARTED): (State.USER_SPEAKING, Action.START_TURN),
    (State.USER_SPEAKING, Event.SPEECH_ENDED): (State.AGENT_TURN, Action.FINISH_SPEECH),
    (State.AGENT_TURN, Event.PLAYBACK_DONE): (State.LISTENING, Action.LISTEN_AGAIN),
    (State.AGENT_TURN, Event.TURN_FAILED): (State.LISTENING, Action.LISTEN_AGAIN),
}


def get_next(state: State, event: Event) -> tuple[State, Action | None]:
    # Without a rule, nothing changes.
    return RULES.get((state, event), (state, None))
