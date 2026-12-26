from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager

from server.audio import TTS_RATE
from server.deepgram import CONNECTION_LOST, DeepgramClient, DeepgramSocket
from server.errors import ServiceError


class SpeechStream:
    def __init__(self, socket: DeepgramSocket):
        self.socket = socket
        self.sentences_sent = 0
        self.sentences_spoken = 0

    async def speak(self, sentence: str) -> None:
        self.sentences_sent += 1
        await self.socket.send({"type": "Speak", "text": sentence})
        await self.socket.send({"type": "Flush"})  # do not wait for more text

    async def finish(self) -> None:
        await self.socket.send({"type": "Close"})

    async def listen(self) -> AsyncIterator[bytes]:
        async for data in self.socket.listen():
            if isinstance(data, bytes):
                yield data
            elif data["type"] == "Flushed":  # one sentence is complete
                self.sentences_spoken += 1

        if self.sentences_spoken < self.sentences_sent:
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
