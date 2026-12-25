"""Text to speech, done by Deepgram. The sound comes back in small pieces."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from server.audio import TTS_RATE
from server.deepgram import CONNECTION_LOST, DeepgramClient, DeepgramSocket
from server.errors import ServiceError


class SpeechStream:
    """One open connection to Deepgram. We use a new one for each answer."""

    def __init__(self, socket: DeepgramSocket):
        self.socket = socket
        self.sentences_sent = 0
        self.sentences_spoken = 0

    async def speak(self, sentence: str) -> None:
        """Send one sentence, and ask for its sound at once."""
        self.sentences_sent += 1
        await self.socket.send({"type": "Speak", "text": sentence})
        await self.socket.send({"type": "Flush"})  # do not wait for more text

    async def finish(self) -> None:
        """No more sentences. Deepgram sends the rest of the sound, then closes."""
        await self.socket.send({"type": "Close"})

    async def listen(self) -> AsyncIterator[bytes]:
        """Hand over each piece of sound (24 kHz) as soon as it arrives."""
        async for data in self.socket.listen():
            if isinstance(data, bytes):
                yield data
            elif data["type"] == "Flushed":  # one sentence is complete
                self.sentences_spoken += 1

        # A normal end comes only after the sound of every sentence.
        if self.sentences_spoken < self.sentences_sent:
            raise ServiceError(CONNECTION_LOST)


class DeepgramTextToSpeech:
    def __init__(self, model: str, deepgram: DeepgramClient):
        self.model = model  # the model also decides the voice
        self.deepgram = deepgram

    @asynccontextmanager
    async def open_stream(self) -> AsyncIterator[SpeechStream]:
        """Use it with "async with", so the connection is always closed."""
        params = {
            "model": self.model,
            "encoding": "linear16",  # Deepgram's name for 16-bit PCM
            "sample_rate": TTS_RATE,
        }
        async with self.deepgram.open_socket("/speak", params) as socket:
            yield SpeechStream(socket)
