import asyncio
import logging
import math
import time
from dataclasses import dataclass

from fastapi import WebSocket, WebSocketDisconnect

from server.audio import FRAME_MS
from server.echo import remove_echo
from server.errors import OUR_MISTAKE, ServiceError
from server.flux import FluxEvent, TurnChange
from server.listener import Listener
from server.overlap import (
    Overlap,
    classify_overlap,
    is_only_stop,
    split_into_words,
)
from server.page import Page
from server.pipeline import Conversation
from server.services import Services
from server.state import Action, Event, State, get_next
from server.tools.toolbox import create_tools
from server.vad import SilenceStopwatch, SpeechChange, SpeechWatcher

LONGEST_PAUSE_MS = 3000
LONGEST_WAIT_FOR_BROWSER = 0.5  # seconds
LATE_ECHO_SECONDS = 0.5  # Flux may notice the last words after they have ended
SPEECH_NOTICED_AFTER = 1.5  # seconds, at most
CLEAR_ECHO_WORDS = 3

logger = logging.getLogger("uvicorn.error")


@dataclass
class ReceivedAudio:
    frames: int = 0
    bytes: int = 0

    def add(self, frame: bytes) -> None:
        self.frames += 1
        self.bytes += len(frame)


class Session:
    def __init__(self, ws: WebSocket, services: Services):
        self.page = Page(ws)
        self.conversation = Conversation(services, create_tools(services.weather))
        self.received = ReceivedAudio()
        self.listener = Listener(
            services.speech_to_text,
            on_event=self.follow_speech,
            on_break=self.drop_question,
            on_problem=self.show_hearing_problem,
        )
        self.stopwatch = SilenceStopwatch()
        self.speech_over_agent = SpeechWatcher()
        self.is_paused = False
        self.paused_ms = 0
        self.overlap = Overlap.IGNORE  # what the user says over the agent
        self.is_over_question = False
        self.has_started_over_agent = False  # the user, with the newest sentence
        self.speech_noticed_at = 0.0  # seconds of the reply that were played
        self.agent_text = ""  # what the microphone may hear from the agent
        self.reply_ended_at = -math.inf
        self.hears_echo = False  # then a voice alone does not pause the agent
        self.state = State.LISTENING
        self.reply_id = 0  # the newest reply
        self.heard_seconds: asyncio.Future[float] | None = None  # while we wait for it
        # An interrupted turn stays here until it has really stopped.
        self.turn_tasks: set[asyncio.Task] = set()

    def start(self) -> None:
        self.hears_echo = False
        self.listener.start()

    def add_audio(self, frame: bytes) -> None:
        self.received.add(frame)
        self.listener.add(frame)
        self.stopwatch.add(frame)

    async def pause_for_user(self, frame: bytes) -> None:
        if not self.page.is_agent_speaking or self.hears_echo:
            return
        change = self.speech_over_agent.add(frame)
        if change is SpeechChange.STARTED:
            await self.pause_agent()
        if change is SpeechChange.ENDED:
            await self.resume_if_quiet()

        self.paused_ms += FRAME_MS
        if self.paused_ms > LONGEST_PAUSE_MS:
            await self.resume_agent()

    async def resume_if_quiet(self) -> None:
        is_quiet = not self.speech_over_agent.is_speech
        if is_quiet and self.overlap is not Overlap.UNDECIDED:
            await self.resume_agent()

    async def pause_agent(self) -> None:
        self.is_paused = True
        self.paused_ms = 0
        await self.page.pause()

    async def resume_agent(self) -> None:
        if self.is_paused:
            self.is_paused = False
            await self.page.resume()

    async def follow_speech(self, event: FluxEvent) -> None:
        if event.change is TurnChange.STARTED:
            self.has_started_over_agent = self.state is State.AGENT_TURN
            self.speech_noticed_at = self.page.playback_clock.read()
        if self.state is not State.USER_SPEAKING:
            self.agent_text = self.find_agent_text()
        if self.state is State.AGENT_TURN:
            await self.follow_speech_over_agent(event)
        if event.change is TurnChange.STARTED:
            await self.handle(Event.SPEECH_STARTED)
        if self.state is State.USER_SPEAKING:
            await self.page.show_live_text(event.text)
        if event.change is TurnChange.ENDED:
            await self.finish_speech(event.text)

    async def follow_speech_over_agent(self, event: FluxEvent) -> None:
        if event.change is TurnChange.STARTED:
            self.is_over_question = self.is_agent_asking()
        is_final = event.change is TurnChange.ENDED
        user_text = remove_echo(event.text, self.agent_text)
        if not user_text and len(split_into_words(event.text)) >= CLEAR_ECHO_WORDS:
            self.hears_echo = True
            await self.resume_agent()
        self.overlap = classify_overlap(user_text, is_final, self.is_over_question)
        if self.overlap is Overlap.INTERRUPT:
            await self.handle(Event.INTERRUPTED)
        else:
            await self.resume_if_quiet()

    def find_agent_text(self) -> str:
        is_late_echo_possible = (
            self.state is State.LISTENING
            and time.perf_counter() - self.reply_ended_at < LATE_ECHO_SECONDS
        )
        turn = self.conversation.turn
        if turn is None or not (self.page.is_agent_speaking or is_late_echo_possible):
            return ""
        speech_start = self.speech_noticed_at - SPEECH_NOTICED_AFTER
        return turn.get_text_between(speech_start, self.page.playback_clock.read())

    def is_agent_asking(self) -> bool:
        turn = self.conversation.turn
        if turn is None or not self.page.is_agent_speaking:
            return False
        return turn.is_asking(self.page.playback_clock.read())

    async def finish_speech(self, question: str) -> None:
        if self.needs_answer(question):
            await self.handle(Event.SPEECH_ENDED, question)
        else:
            await self.handle(Event.NOTHING_TO_ANSWER)

    def needs_answer(self, text: str) -> bool:
        user_text = remove_echo(text, self.agent_text)
        if not user_text or is_only_stop(user_text):
            return False
        if self.has_started_over_agent:
            overlap = classify_overlap(user_text, True, self.is_over_question)
            return overlap is Overlap.INTERRUPT
        return True

    async def drop_question(self) -> None:
        await self.handle(Event.HEARING_LOST)

    async def show_hearing_problem(self, message: str) -> None:
        await self.page.show_problem(f"{message} Press Stop, and then Start.")

    async def finish_playback(self, reply_id: int) -> None:
        if reply_id != self.reply_id:
            return
        self.reply_ended_at = time.perf_counter()
        if self.listener.is_in_turn:
            await self.handle(Event.PLAYBACK_DONE_WHILE_USER_SPEAKS)
        else:
            await self.handle(Event.PLAYBACK_DONE)

    async def handle(self, event: Event, question: str = "") -> None:
        self.state, action = get_next(self.state, event)
        if action is Action.FOLLOW_USER:
            await self.page.show_state("user_speaking")
        if action is Action.INTERRUPT_AGENT:
            await self.interrupt()
            await self.page.show_state("user_speaking")
        if action is Action.START_TURN:
            self.start_turn(question)
            await self.page.show_state("thinking")
        if action is Action.LISTEN_AGAIN:
            await self.listen_again()

    async def listen_again(self) -> None:
        self.stopwatch.reset()
        # What Flux heard during the agent's turn is not a new question.
        self.listener.forget_turn()
        await self.page.show_state("listening")

    async def stop(self, heard_seconds: float) -> None:
        self.listener.stop()
        self.stop_turn()
        if self.state is State.AGENT_TURN:
            self.conversation.interrupt(self.reply_id, heard_seconds)
        self.stopwatch.reset()
        self.state = State.LISTENING
        await self.page.show_state("listening")

    def start_turn(self, question: str) -> None:
        self.reply_id += 1
        self.speech_over_agent.reset()
        self.is_paused = False
        self.overlap = Overlap.IGNORE
        self.is_over_question = False
        silence_ms = self.stopwatch.read_ms()
        task = asyncio.create_task(self.run_turn(self.reply_id, question, silence_ms))
        self.turn_tasks.add(task)
        task.add_done_callback(self.turn_tasks.discard)

    def stop_turn(self) -> None:
        for task in self.turn_tasks:
            if not task.cancelling():  # it may be closing its connections already
                task.cancel()

    async def interrupt(self) -> None:
        self.stop_turn()
        heard_seconds = 0.0
        if self.page.is_agent_speaking:
            heard_seconds = await self.ask_heard_seconds()
        if self.is_over_question:
            heard_seconds = math.inf  # an answer makes no sense without its question
        self.conversation.interrupt(self.reply_id, heard_seconds)

    async def ask_heard_seconds(self) -> float:
        estimate = self.page.playback_clock.read()
        self.heard_seconds = asyncio.Future()
        await self.page.stop_playback(self.reply_id)
        try:
            return await asyncio.wait_for(self.heard_seconds, LONGEST_WAIT_FOR_BROWSER)
        except TimeoutError:
            logger.warning("The browser did not say how much was heard")
            return estimate
        finally:
            self.heard_seconds = None

    def receive_heard_seconds(self, reply_id: int, heard_seconds: float) -> None:
        is_expected = self.heard_seconds and not self.heard_seconds.done()
        if is_expected and reply_id == self.reply_id:
            self.heard_seconds.set_result(heard_seconds)

    async def close(self) -> None:
        self.listener.stop()
        self.stop_turn()
        await self.listener.close()
        if self.turn_tasks:
            await asyncio.wait(self.turn_tasks)

    async def run_turn(
        self, reply_id: int, question: str, silence_ms: float | None
    ) -> None:
        try:
            trace = await self.conversation.run_turn(
                reply_id, question, silence_ms, self.page
            )
            await self.page.finish(reply_id, trace.marks)
        except WebSocketDisconnect:
            pass  # the browser left while we were sending
        except ServiceError as error:
            logger.warning("Turn failed: %s", error)
            await self.show_turn_problem(str(error))
        except Exception:  # a mistake in our own code, so the user gets no details
            logger.exception("Turn failed")
            await self.show_turn_problem(OUR_MISTAKE)

    async def show_turn_problem(self, message: str) -> None:
        await self.page.show_problem(message)
        await self.handle(Event.TURN_FAILED)
