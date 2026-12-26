import asyncio
import logging
from collections import deque
from dataclasses import dataclass

from fastapi import WebSocket, WebSocketDisconnect

from server.audio import FRAME_MS
from server.errors import ServiceError
from server.listener import Listener
from server.page import Page
from server.pipeline import Conversation
from server.services import Services
from server.speech import LiveSpeech
from server.state import Action, Event, State, get_next
from server.vad import SpeechDetector, SpeechStarted

EARLIER_FRAMES = 300 // FRAME_MS  # the detector needs a moment to notice a voice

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
        self.conversation = Conversation(services)
        self.listener = Listener(services.flux)
        self.received = ReceivedAudio()
        self.detector = SpeechDetector()
        self.state = State.LISTENING
        self.earlier_frames: deque[bytes] = deque(maxlen=EARLIER_FRAMES)
        self.speech: LiveSpeech | None = None
        # An interrupted turn stays here until it has really stopped.
        self.turn_tasks: set[asyncio.Task] = set()

    def start(self) -> None:
        self.listener.start()

    async def add_audio(self, frame: bytes) -> None:
        self.received.add(frame)
        self.listener.add(frame)
        # During the agent's turn, the microphone may hear the agent's own voice.
        if self.state is not State.AGENT_TURN:
            await self.detect_speech(frame)
        if self.speech:
            self.speech.add(frame)
        elif self.state is State.LISTENING:
            self.earlier_frames.append(frame)

    async def detect_speech(self, frame: bytes) -> None:
        for found in self.detector.add(frame):
            if isinstance(found, SpeechStarted):
                await self.handle(Event.SPEECH_STARTED)
            else:
                self.listener.log("Silence timer: ENDED")
                await self.handle(Event.SPEECH_ENDED, found.silence_ms)

    async def finish_playback(self) -> None:
        await self.handle(Event.PLAYBACK_DONE)

    async def handle(self, event: Event, silence_ms: float = 0.0) -> None:
        self.state, action = get_next(self.state, event)
        if action is Action.START_TURN:
            self.start_turn()
            await self.page.show_state("user_speaking")
        if action is Action.FINISH_SPEECH:
            self.finish_speech(silence_ms)
            await self.page.show_state("thinking")
        if action is Action.LISTEN_AGAIN:
            await self.listen_again()

    async def listen_again(self) -> None:
        self.detector.reset()
        self.earlier_frames.clear()
        await self.page.show_state("listening")

    async def stop(self) -> None:
        self.listener.stop()
        self.stop_turn()
        self.speech = None
        self.state = State.LISTENING
        await self.listen_again()

    def start_turn(self) -> None:
        self.speech = LiveSpeech()
        for frame in self.earlier_frames:
            self.speech.add(frame)
        self.earlier_frames.clear()
        task = asyncio.create_task(self.run_turn(self.speech))
        self.turn_tasks.add(task)
        task.add_done_callback(self.turn_tasks.discard)

    def finish_speech(self, silence_ms: float) -> None:
        self.speech.finish(silence_ms)
        self.speech = None

    def stop_turn(self) -> None:
        for task in self.turn_tasks:
            if not task.cancelling():  # it may be closing its connections already
                task.cancel()

    async def close(self) -> None:
        self.stop_turn()
        await self.listener.close()
        if self.turn_tasks:
            await asyncio.wait(self.turn_tasks)

    async def run_turn(self, speech: LiveSpeech) -> None:
        try:
            trace = await self.conversation.run_turn(speech, self.page)
            await self.page.finish(trace.marks)
        except WebSocketDisconnect:
            pass  # the browser left while we were sending
        except ServiceError as error:
            logger.warning("Turn failed: %s", error)
            await self.show_problem(str(error), speech)
        except Exception:  # a mistake in our own code, so the user gets no details
            logger.exception("Turn failed")
            await self.show_problem("Something went wrong on the server.", speech)

    async def show_problem(self, message: str, speech: LiveSpeech) -> None:
        await speech.finished.wait()  # do not interrupt the user
        await self.page.show_problem(message)
        await self.handle(Event.TURN_FAILED)
