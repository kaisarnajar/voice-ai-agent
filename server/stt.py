"""Speech to text, done by Deepgram. We send a whole recording and get its text."""

import httpx

from server.audio import MIC_RATE
from server.deepgram import DeepgramClient
from server.errors import ServiceError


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


def read_transcript(response: httpx.Response) -> str:
    """Find the text in Deepgram's answer."""
    try:
        # We send one channel, and the first alternative is the best guess.
        channel = response.json()["results"]["channels"][0]
        return channel["alternatives"][0]["transcript"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise ServiceError("Deepgram sent an answer we do not understand.") from None
