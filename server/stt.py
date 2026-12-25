"""Speech to text, done by Deepgram.

transcribe() sends a whole recording and waits for its text.
open_stream() sends the sound while the user talks, and the text comes meanwhile.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx

from server.audio import MIC_RATE
from server.deepgram import CONNECTION_LOST, DeepgramClient, DeepgramSocket
from server.errors import ServiceError


@dataclass
class Transcript:
    """The text of one part of the question."""

    text: str
    is_final: bool  # False means it is a first guess, and may still change


class TranscriptStream:
    """One open connection to Deepgram. We use a new one for each question."""

    def __init__(self, socket: DeepgramSocket):
        self.socket = socket

    async def send_audio(self, frame: bytes) -> None:
        """Send the next piece of the user's speech (16 kHz)."""
        await self.socket.send(frame)

    async def finish(self) -> None:
        """No more sound. Deepgram sends the rest of the text, then closes."""
        await self.socket.send({"type": "CloseStream"})

    async def listen(self) -> AsyncIterator[Transcript]:
        """Hand over each text as soon as it arrives."""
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

    async def transcribe(self, audio: bytes) -> str:
        """Turn the user's speech (16 kHz) into text. Silence gives empty text."""
        response = await self.deepgram.post(
            "/listen",
            params={
                "model": self.model,
                "encoding": "linear16",  # Deepgram's name for 16-bit PCM
                "sample_rate": MIC_RATE,
                "smart_format": "true",  # adds capitals and punctuation
            },
            body=audio,
            content_type="application/octet-stream",
        )
        return read_transcript(response)

    @asynccontextmanager
    async def open_stream(self) -> AsyncIterator[TranscriptStream]:
        """Use it with "async with", so the connection is always closed."""
        params = {
            "model": self.model,
            "encoding": "linear16",
            "sample_rate": MIC_RATE,
            "smart_format": "true",
            "interim_results": "true",  # also send the first guesses
        }
        async with self.deepgram.open_socket("/listen", params) as socket:
            yield TranscriptStream(socket)


def read_transcript(response: httpx.Response) -> str:
    """Find the text in Deepgram's answer."""
    try:
        # We send one channel, and the first alternative is the best guess.
        channel = response.json()["results"]["channels"][0]
        return channel["alternatives"][0]["transcript"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise ServiceError("Deepgram sent an answer we do not understand.") from None
