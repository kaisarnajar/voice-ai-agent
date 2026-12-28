from enum import StrEnum

from server.records.trace import TalkOverNote, Trace

WORDS_COME_AFTER_MS = 1500  # at most, so a pause may be over before its words come


class Reason(StrEnum):
    NEW_WORDS = "new_words"
    ANSWER = "answer"
    LISTENING_SOUND = "listening_sound"
    ECHO = "echo"
    NO_WORDS = "no_words"
    LONGEST_PAUSE = "longest_pause"


class TalkOverNotes:
    """Notes in the trace why the agent stopped or went on, but never the words."""

    def __init__(self, trace: Trace):
        self.trace = trace
        self.current: TalkOverNote | None = None  # about the newest speech
        self.is_interrupted = False

    def start_speech(self) -> None:
        note = self.current
        if note is None or note.decided is None:
            return
        if self.trace.read_ms() - note.decided > WORDS_COME_AFTER_MS:
            self.current = None

    def pause(self) -> None:
        if not self.is_interrupted:
            self.add_note()
            self.current.paused = self.trace.read_ms()

    def go_on(self, reason: Reason) -> None:
        if self.current:
            self.decide("went_on", reason)

    def interrupt(self, reason: Reason) -> None:
        if self.current is None or self.current.reason is Reason.ECHO:
            self.add_note()
        self.decide("interrupted", reason)
        self.current = None
        self.is_interrupted = True

    def hear(self, reason: Reason, is_final: bool) -> None:
        if self.current is None and is_final and reason is Reason.LISTENING_SOUND:
            self.add_note()
            self.go_on(reason)
        note = self.current
        if note and note.reason is Reason.NO_WORDS:
            note.reason = reason  # the words came after the decision
        if note and note.decided is not None and is_final:
            self.current = None

    def add_note(self) -> None:
        self.current = TalkOverNote()
        self.trace.talk_overs.append(self.current)

    def decide(self, decision: str, reason: Reason) -> None:
        self.current.decided = self.trace.read_ms()
        self.current.decision = decision
        self.current.reason = reason
