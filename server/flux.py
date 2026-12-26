import logging
from collections.abc import AsyncGenerator, AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from enum import Enum

from server.audio import MIC_RATE, Rechunker, ms_to_bytes
from server.deepgram import CONNECTION_LOST, DeepgramClient, DeepgramSocket
from server.errors import ServiceError

CHUNK_BYTES = ms_to_bytes(80, MIC_RATE)  # the size Deepgram recommends

logger = logging.getLogger("uvicorn.error")


class TurnChange(Enum):
    STARTED = "StartOfTurn"
    UPDATED = "Update"
    ENDED = "EndOfTurn"


KNOWN_CHANGES = [change.value for change in TurnChange]


@dataclass
class FluxEvent:
    change: TurnChange
    text: str  # everything the user has said in this turn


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
                yield FluxEvent(TurnChange(message["event"]), message["transcript"])
            else:
                logger.warning("Unknown message from Flux: %s", message)

        # We close the connection ourselves, so Flux should never do it first.
        raise ServiceError(CONNECTION_LOST)


class FluxSpeechToText:
    def __init__(
        self,
        model: str,
        end_of_turn_threshold: float,
        deepgram: DeepgramClient,
        key_terms: Sequence[str] = (),
    ):
        self.model = model
        self.end_of_turn_threshold = end_of_turn_threshold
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
        async with self.deepgram.open_socket("/v2/listen", params) as socket:
            yield FluxStream(socket)
