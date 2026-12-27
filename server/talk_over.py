import math
import time

from server.audio import FRAME_MS
from server.conversation import Conversation
from server.echo import remove_echo
from server.flux import FluxEvent, TurnChange
from server.overlap import (
    Overlap,
    classify_overlap,
    is_only_stop,
    split_into_words,
)
from server.page import Page
from server.vad import SpeechChange, SpeechWatcher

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
        self.start_reply()

    def start_call(self) -> None:
        self.hears_echo = False

    def start_reply(self) -> None:
        self.speech_watcher.reset()
        self.is_paused = False
        self.paused_ms = 0
        self.overlap = Overlap.IGNORE
        self.is_over_question = False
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
            await self.resume_agent()

    async def pause_agent(self) -> None:
        self.is_paused = True
        self.paused_ms = 0
        await self.page.pause()

    async def resume_if_quiet(self) -> None:
        is_quiet = not self.speech_watcher.is_speech
        if is_quiet and self.overlap is not Overlap.UNDECIDED:
            await self.resume_agent()

    async def resume_agent(self) -> None:
        if self.is_paused:
            self.is_paused = False
            await self.page.resume()

    def start_speech(self, is_agents_turn: bool) -> None:
        self.speech_noticed_at = self.page.playback_clock.read()
        self.has_started_over_agent = is_agents_turn
        if is_agents_turn:
            self.is_over_question = self.is_agent_asking()

    def update_agent_text(self) -> None:
        self.agent_text = self.find_agent_text()

    async def is_interruption(self, event: FluxEvent) -> bool:
        is_final = event.change is TurnChange.ENDED
        user_text = remove_echo(event.text, self.agent_text)
        if not user_text and len(split_into_words(event.text)) >= CLEAR_ECHO_WORDS:
            self.hears_echo = True
            await self.resume_agent()

        self.overlap = classify_overlap(user_text, is_final, self.is_over_question)
        if self.overlap is Overlap.INTERRUPT:
            return True
        await self.resume_if_quiet()
        return False

    def needs_answer(self, text: str) -> bool:
        user_text = remove_echo(text, self.agent_text)
        if not user_text or is_only_stop(user_text):
            return False
        if self.has_started_over_agent:
            overlap = classify_overlap(user_text, True, self.is_over_question)
            return overlap is Overlap.INTERRUPT
        return True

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
