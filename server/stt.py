from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from server.audio import MIC_RATE
from server.deepgram import CONNECTION_LOST, DeepgramClient, DeepgramSocket
from server.errors import ServiceError


@dataclass
class Transcript:
    text: str
    is_final: bool  # False: a guess that may still change


class TranscriptStream:
    def __init__(self, socket: DeepgramSocket):
        self.socket = socket

    async def send_audio(self, frame: bytes) -> None:
        await self.socket.send(frame)

    async def finish(self) -> None:
        await self.socket.send({"type": "CloseStream"})

    async def listen(self) -> AsyncIterator[Transcript]:
        is_complete = False
        async for message in self.socket.listen():
            if message["type"] == "Results":
                yield read_result(message)
            if message["type"] == "Metadata":  # Deepgram's last message
                is_complete = True

        if not is_complete:
            raise ServiceError(CONNECTION_LOST)


def read_result(message: dict) -> Transcript:
    # The first alternative is the best guess.
    text = message["channel"]["alternatives"][0]["transcript"]
    return Transcript(text, message["is_final"])


class DeepgramSpeechToText:
    def __init__(self, model: str, deepgram: DeepgramClient):
        self.model = model
        self.deepgram = deepgram

    @asynccontextmanager
    async def open_stream(self) -> AsyncGenerator[TranscriptStream]:
        params = {
            "model": self.model,
            "encoding": "linear16",  # Deepgram's name for 16-bit PCM
            "sample_rate": MIC_RATE,
            "smart_format": "true",
            "interim_results": "true",
        }
        async with self.deepgram.open_socket("/v1/listen", params) as socket:
            yield TranscriptStream(socket)
