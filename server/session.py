import asyncio
import logging
from dataclasses import dataclass

from fastapi import WebSocket, WebSocketDisconnect

from server.errors import ServiceError
from server.messages import MessageError
from server.page import Page
from server.pipeline import Conversation
from server.services import Services
from server.speech import LiveSpeech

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
        self.received = ReceivedAudio()
        self.speech: LiveSpeech | None = None
        # An interrupted turn stays here until it has really stopped.
        self.turn_tasks: set[asyncio.Task] = set()

    def add_audio(self, frame: bytes) -> None:
        self.received.add(frame)
        if self.speech:
            self.speech.add(frame)

    def start_listening(self) -> None:
        self.stop_turn()
        self.speech = LiveSpeech()
        task = asyncio.create_task(self.run_turn(self.speech))
        self.turn_tasks.add(task)
        task.add_done_callback(self.turn_tasks.discard)

    def finish_listening(self) -> None:
        if not self.speech:
            raise MessageError("end_of_speech needs a start before it")
        self.speech.finish()
        self.speech = None

    def stop_turn(self) -> None:
        for task in self.turn_tasks:
            if not task.cancelling():  # it may be closing its connections already
                task.cancel()

    async def close(self) -> None:
        self.stop_turn()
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
