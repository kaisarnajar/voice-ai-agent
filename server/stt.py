"""Speech to text, done by Deepgram. We send a whole recording and get its text."""

import httpx

from server.audio import MIC_RATE
from server.errors import ServiceError

DEEPGRAM_URL = "https://api.deepgram.com/v1/listen"
TIMEOUT = 10.0  # seconds without any answer before we give up


class DeepgramSpeechToText:
    def __init__(self, api_key: str, model: str, client: httpx.AsyncClient):
        self.api_key = api_key
        self.model = model
        self.client = client  # tests pass one that never uses the internet

    async def transcribe(self, audio: bytes) -> str:
        """Turn the user's speech (16 kHz) into text. Silence gives empty text."""
        try:
            response = await self.client.post(
                DEEPGRAM_URL,
                params={
                    "model": self.model,
                    "encoding": "linear16",  # Deepgram's name for 16-bit PCM
                    "sample_rate": MIC_RATE,
                    "smart_format": "true",  # adds capitals and punctuation
                },
                headers={
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": "application/octet-stream",
                },
                content=audio,
                timeout=TIMEOUT,
            )
        except httpx.TimeoutException:
            raise ServiceError("Speech to text took too long.") from None
        except httpx.RequestError:
            raise ServiceError("We could not reach Deepgram.") from None

        check_status(response)
        return read_transcript(response)


def check_status(response: httpx.Response) -> None:
    if response.status_code == 401:
        raise ServiceError("Deepgram refused the key. Check DEEPGRAM_API_KEY.")
    if response.status_code != 200:
        raise ServiceError(f"Speech to text failed (error {response.status_code}).")


def read_transcript(response: httpx.Response) -> str:
    """Find the text in Deepgram's answer."""
    try:
        # We send one channel, and the first alternative is the best guess.
        channel = response.json()["results"]["channels"][0]
        return channel["alternatives"][0]["transcript"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise ServiceError("Deepgram sent an answer we do not understand.") from None
