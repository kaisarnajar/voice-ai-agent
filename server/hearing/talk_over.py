import math
import time

from server.audio import FRAME_MS
from server.call.conversation import Conversation
from server.call.page import Page
from server.hearing.echo import remove_echo
from server.hearing.flux import FluxEvent, TurnChange
from server.hearing.overlap import (
    Overlap,
    classify_overlap,
    is_only_stop,
    split_into_words,
)
from server.hearing.talk_over_notes import Reason, TalkOverNotes
from server.hearing.vad import SpeechChange, SpeechWatcher
from server.records.trace import Trace

LONGEST_PAUSE_MS = 3000
LATE_ECHO_SECONDS = 0.5  # Flux may notice the last words after they have ended
SPEECH_NOTICED_AFTER = 1.5  # seconds, at most
CLEAR_ECHO_WORDS = 3


class TalkOver:
    """Decides what a voice means while the agent talks: the user, or an echo."""

    def __init__(self, page: Page, conversation: Conversation):
        self.page = page
        self.conversation = conversation
        self.hears_echo = False  # then a voice alone does not pause the agent
        self.speech_noticed_at = 0.0  # seconds of the reply that were played
        self.agent_text = ""  # what the microphone may hear from the agent
        self.has_started_over_agent = False  # the user, with the newest sentence
        self.speech_watcher = SpeechWatcher()
        self.start_reply(Trace(turn_id=0))

    def start_call(self) -> None:
        self.hears_echo = False

    def start_reply(self, trace: Trace) -> None:
        self.notes = TalkOverNotes(trace)
        self.reason_to_go_on = Reason.NO_WORDS
        self.speech_watcher.reset()
        self.is_paused = False
        self.paused_ms = 0
        self.overlap = Overlap.IGNORE
        self.is_over_question = False
        self.is_over_goodbye = False
        self.reply_ended_at = -math.inf

    def end_reply(self) -> None:
        self.reply_ended_at = time.perf_counter()

    async def add_audio(self, frame: bytes) -> None:
        """A voice pauses the agent, before we know its words."""
        if not self.page.is_agent_speaking or self.hears_echo:
            return
        change = self.speech_watcher.add(frame)
        if change is SpeechChange.STARTED:
            await self.pause_agent()
        if change is SpeechChange.ENDED:
            await self.resume_if_quiet()

        self.paused_ms += FRAME_MS
        if self.paused_ms > LONGEST_PAUSE_MS:
            await self.resume_agent(Reason.LONGEST_PAUSE)

    async def pause_agent(self) -> None:
        self.is_paused = True
        self.paused_ms = 0
        self.reason_to_go_on = Reason.NO_WORDS
        self.notes.pause()
        await self.page.pause()

    async def resume_if_quiet(self) -> None:
        is_quiet = not self.speech_watcher.is_speech
        if is_quiet and self.overlap is not Overlap.UNDECIDED:
            await self.resume_agent(self.reason_to_go_on)

    async def resume_agent(self, reason: Reason) -> None:
        if self.is_paused:
            self.is_paused = False
            self.notes.go_on(reason)
            await self.page.resume()

    def start_speech(self, is_agents_turn: bool, is_ending: bool) -> None:
        self.notes.start_speech()
        self.speech_noticed_at = self.page.playback_clock.read()
        self.has_started_over_agent = is_agents_turn
        self.is_over_goodbye = is_ending
        if is_agents_turn:
            self.is_over_question = self.is_agent_asking()

    def start_typed_text(self) -> None:
        """Typed words are never an echo or only a listening sound."""
        self.agent_text = ""
        self.has_started_over_agent = False
        self.is_over_question = self.is_agent_asking()

    def update_agent_text(self) -> None:
        self.agent_text = self.find_agent_text()

    async def is_interruption(self, event: FluxEvent) -> bool:
        is_final = event.change is TurnChange.ENDED
        user_text = remove_echo(event.text, self.agent_text)
        self.overlap = self.classify(user_text, is_final)
        if self.overlap is Overlap.INTERRUPT:
            is_answer = self.is_over_question
            self.notes.interrupt(Reason.ANSWER if is_answer else Reason.NEW_WORDS)
            return True

        word_count = len(split_into_words(event.text))
        self.reason_to_go_on = self.find_reason_to_go_on(word_count)
        self.notes.hear(self.reason_to_go_on, is_final)
        if not user_text and word_count >= CLEAR_ECHO_WORDS:
            self.hears_echo = True
            await self.resume_agent(Reason.ECHO)
        await self.resume_if_quiet()
        return False

    def find_reason_to_go_on(self, word_count: int) -> Reason:
        if self.overlap is Overlap.LISTENING_SOUND:
            return Reason.LISTENING_SOUND
        if self.overlap is Overlap.IGNORE and word_count > 0:
            return Reason.ECHO  # all the words were the agent's own
        return Reason.NO_WORDS

    def get_user_text(self, text: str) -> str:
        return remove_echo(text, self.agent_text)

    def needs_answer(self, text: str) -> bool:
        user_text = self.get_user_text(text)
        if not user_text or is_only_stop(user_text):
            return False
        if self.has_started_over_agent:
            return self.classify(user_text, is_final=True) is Overlap.INTERRUPT
        return True

    def classify(self, user_text: str, is_final: bool) -> Overlap:
        return classify_overlap(
            user_text, is_final, self.is_over_question, self.is_over_goodbye
        )

    def find_agent_text(self) -> str:
        turn = self.conversation.turn
        seconds_since_reply = time.perf_counter() - self.reply_ended_at
        is_late_echo_possible = seconds_since_reply < LATE_ECHO_SECONDS
        if turn is None or not (self.page.is_agent_speaking or is_late_echo_possible):
            return ""
        speech_start = self.speech_noticed_at - SPEECH_NOTICED_AFTER
        heard_seconds = self.page.playback_clock.read()
        return turn.answer.get_text_between(speech_start, heard_seconds)

    def is_agent_asking(self) -> bool:
        turn = self.conversation.turn
        if turn is None or not self.page.is_agent_speaking:
            return False
        return turn.answer.is_asking(self.page.playback_clock.read())
