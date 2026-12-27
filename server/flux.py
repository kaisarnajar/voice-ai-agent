from collections.abc import AsyncGenerator, AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from enum import Enum

from server.audio import MIC_RATE, Rechunker, ms_to_bytes
from server.deepgram import CONNECTION_LOST, DeepgramClient, DeepgramSocket
from server.errors import ServiceError
from server.log import logger

CHUNK_BYTES = ms_to_bytes(80, MIC_RATE)  # the size Deepgram recommends


class TurnChange(Enum):
    STARTED = "StartOfTurn"
    UPDATED = "Update"
    PROBABLY_ENDED = "EagerEndOfTurn"
    RESUMED = "TurnResumed"  # it had not ended after all
    ENDED = "EndOfTurn"


KNOWN_CHANGES = [change.value for change in TurnChange]


@dataclass
class FluxEvent:
    change: TurnChange
    text: str  # everything the user has said in this turn
    word_confidence: list[float | None] = field(default_factory=list)  # from 0 to 1


def read_word_confidence(message: dict) -> list[float | None]:
    words = message.get("words")
    if not isinstance(words, list):
        return []
    return [read_confidence(word) for word in words]


def read_confidence(word: dict) -> float | None:
    try:
        confidence = float(word["confidence"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    return round(confidence, 2) if 0 <= confidence <= 1 else None


class FluxStream:
    def __init__(self, socket: DeepgramSocket):
        self.socket = socket
        self.rechunker = Rechunker(CHUNK_BYTES)

    async def send_audio(self, sound: bytes) -> None:
        for chunk in self.rechunker.add(sound):
            await self.socket.send(chunk)

    async def end_turn(self) -> None:
        await self.socket.send({"type": "ForceEndTurn"})

    async def listen(self) -> AsyncIterator[FluxEvent]:
        async for message in self.socket.listen():
            if message["type"] in ("Connected", "Warning"):
                continue
            if message["type"] == "TurnInfo" and message["event"] in KNOWN_CHANGES:
                yield FluxEvent(
                    TurnChange(message["event"]),
                    message["transcript"],
                    read_word_confidence(message),
                )
            else:
                logger.warning("Unknown message from Flux: %s", message)

        # We close the connection ourselves, so Flux should never do it first.
        raise ServiceError(CONNECTION_LOST)


class FluxSpeechToText:
    def __init__(
        self,
        model: str,
        end_of_turn_threshold: float,
        eager_end_of_turn_threshold: float | None,
        deepgram: DeepgramClient,
        key_terms: Sequence[str] = (),
    ):
        self.model = model
        self.end_of_turn_threshold = end_of_turn_threshold
        self.eager_end_of_turn_threshold = eager_end_of_turn_threshold
        self.deepgram = deepgram
        self.key_terms = key_terms

    @asynccontextmanager
    async def open_stream(self) -> AsyncGenerator[FluxStream]:
        params = {
            "model": self.model,
            "encoding": "linear16",  # Deepgram's name for 16-bit PCM
            "sample_rate": MIC_RATE,
            "eot_threshold": self.end_of_turn_threshold,
            "keyterm": self.key_terms,
        }
        if self.eager_end_of_turn_threshold is not None:
            params["eager_eot_threshold"] = self.eager_end_of_turn_threshold
        async with self.deepgram.open_socket("/v2/listen", params) as socket:
            yield FluxStream(socket)
