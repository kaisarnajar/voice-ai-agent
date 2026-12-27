from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager

from server.audio import BYTES_PER_SAMPLE, TTS_RATE
from server.deepgram import CONNECTION_LOST, DeepgramClient, DeepgramSocket
from server.errors import ServiceError

BYTES_PER_SECOND = TTS_RATE * BYTES_PER_SAMPLE


class SpeechStream:
    def __init__(self, socket: DeepgramSocket):
        self.socket = socket
        self.sentences_sent = 0
        self.is_finished = False
        self.sentence_ends: list[float] = []  # in seconds of sound

    async def speak(self, sentence: str) -> None:
        self.sentences_sent += 1
        await self.socket.send({"type": "Speak", "text": sentence})
        await self.socket.send({"type": "Flush"})  # do not wait for more text

    async def finish(self) -> None:
        self.is_finished = True
        await self.socket.send({"type": "Close"})

    def has_nothing_to_say(self) -> bool:
        """For example, while a tool looks something up."""
        return not self.is_finished and len(self.sentence_ends) >= self.sentences_sent

    async def listen(self) -> AsyncIterator[bytes]:
        sound_bytes = 0
        async for data in self.socket.listen(self.has_nothing_to_say):
            if isinstance(data, bytes):
                sound_bytes += len(data)
                yield data
            elif data["type"] == "Flushed":  # one sentence is complete
                self.sentence_ends.append(sound_bytes / BYTES_PER_SECOND)

        if len(self.sentence_ends) < self.sentences_sent:
            raise ServiceError(CONNECTION_LOST)


class DeepgramTextToSpeech:
    def __init__(self, model: str, deepgram: DeepgramClient):
        self.model = model
        self.deepgram = deepgram

    @asynccontextmanager
    async def open_stream(self) -> AsyncGenerator[SpeechStream]:
        params = {
            "model": self.model,
            "encoding": "linear16",  # Deepgram's name for 16-bit PCM
            "sample_rate": TTS_RATE,
        }
        async with self.deepgram.open_socket("/v1/speak", params) as socket:
            yield SpeechStream(socket)
