from enum import Enum, auto


class State(Enum):
    LISTENING = auto()
    USER_SPEAKING = auto()
    AGENT_TURN = auto()


class Event(Enum):
    SPEECH_STARTED = auto()
    SPEECH_ENDED = auto()
    NOTHING_TO_ANSWER = auto()
    HEARING_LOST = auto()
    INTERRUPTED = auto()
    PLAYBACK_DONE = auto()
    PLAYBACK_DONE_WHILE_USER_SPEAKS = auto()
    TURN_FAILED = auto()
    ANNOUNCEMENT = auto()


class Action(Enum):
    FOLLOW_USER = auto()
    START_TURN = auto()
    ANNOUNCE = auto()
    INTERRUPT_AGENT = auto()
    LISTEN_AGAIN = auto()


RULES = {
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


def get_next(state: State, event: Event) -> tuple[State, Action | None]:
    # Without a rule, nothing changes.
    return RULES.get((state, event), (state, None))
