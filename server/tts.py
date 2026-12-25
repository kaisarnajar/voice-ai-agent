"""Text to speech, done by Deepgram.

speak() sends the whole answer and waits for its whole sound.
open_stream() sends sentence by sentence, and the sound comes in small pieces.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import websockets
from websockets.asyncio.client import ClientConnection

from server.audio import TTS_RATE
from server.deepgram import TIMEOUT, TOO_SLOW, DeepgramClient
from server.errors import ServiceError

CONNECTION_LOST = "We lost the connection to Deepgram."

logger = logging.getLogger("uvicorn.error")


class SpeechStream:
    """One open connection to Deepgram. We use a new one for each answer."""

    def __init__(self, ws: ClientConnection):
        self.ws = ws
        self.sentences_sent = 0
        self.sentences_spoken = 0

    async def speak(self, sentence: str) -> None:
        """Send one sentence, and ask for its sound at once."""
        self.sentences_sent += 1
        await self.send({"type": "Speak", "text": sentence})
        await self.send({"type": "Flush"})  # do not wait for more text

    async def finish(self) -> None:
        """No more sentences. Deepgram sends the rest of the sound, then closes."""
        await self.send({"type": "Close"})

    async def send(self, message: dict) -> None:
        try:
            await self.ws.send(json.dumps(message))
        except websockets.ConnectionClosed:
            raise ServiceError(CONNECTION_LOST) from None

    async def listen(self) -> AsyncIterator[bytes]:
        """Hand over each piece of sound (24 kHz) as soon as it arrives."""
        while True:
            try:
                async with asyncio.timeout(TIMEOUT):
                    data = await self.ws.recv()
            except TimeoutError:
                raise ServiceError(TOO_SLOW) from None
            except websockets.ConnectionClosed:
                break

            if isinstance(data, bytes):
                yield data
            else:
                self.read_message(json.loads(data))

        # A normal end comes only after the sound of every sentence.
        if self.sentences_spoken < self.sentences_sent:
            raise ServiceError(CONNECTION_LOST)

    def read_message(self, message: dict) -> None:
        if message["type"] == "Flushed":  # one sentence is complete
            self.sentences_spoken += 1
        if message["type"] == "Warning":
            logger.warning("Deepgram warning: %s", message)
        if message["type"] == "Error":
            logger.warning("Deepgram error: %s", message)
            raise ServiceError("Deepgram could not make the voice.")


class DeepgramTextToSpeech:
    def __init__(self, model: str, deepgram: DeepgramClient):
        self.model = model  # the model also decides the voice
        self.deepgram = deepgram

    async def speak(self, text: str) -> bytes:
        """Turn the answer into sound (24 kHz)."""
        response = await self.deepgram.post(
            "/speak",
            params={
                "model": self.model,
                "encoding": "linear16",  # Deepgram's name for 16-bit PCM
                "sample_rate": TTS_RATE,
                "container": "none",  # only the sound, without a file header
            },
            body=json.dumps({"text": text}).encode(),
            content_type="application/json",
        )
        if not response.content:
            raise ServiceError("Deepgram sent no sound.")
        return response.content

    @asynccontextmanager
    async def open_stream(self) -> AsyncIterator[SpeechStream]:
        """Use it with "async with", so the connection is always closed."""
        ws = await self.deepgram.open_socket(
            "/speak",
            params={
                "model": self.model,
                "encoding": "linear16",
                "sample_rate": TTS_RATE,
            },
        )
        try:
            yield SpeechStream(ws)
        finally:
            await ws.close()
