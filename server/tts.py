"""Text to speech, done by Deepgram. We send the answer and get its whole sound."""

import json

from server.audio import TTS_RATE
from server.deepgram import DeepgramClient
from server.errors import ServiceError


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
