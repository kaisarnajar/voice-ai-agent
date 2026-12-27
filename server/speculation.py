import asyncio
from collections.abc import AsyncIterator

from server.errors import OUR_MISTAKE, ServiceError
from server.llm import AnswerCutOff, LanguageModel, LLMRequest, ToolRequest
from server.log import logger

type Piece = str | ToolRequest

NO_MORE_PIECES = None


class Draft:
    """An answer that the model writes before we know that the turn has ended."""

    def __init__(self, language_model: LanguageModel, request: LLMRequest):
        self.language_model = language_model
        self.request = request
        self.pieces: asyncio.Queue[Piece | Exception | None] = asyncio.Queue()
        self.task = asyncio.create_task(self.write())

    async def write(self) -> None:
        try:
            async for piece in self.language_model.stream_reply(self.request):
                self.pieces.put_nowait(piece)
            self.pieces.put_nowait(NO_MORE_PIECES)
        except (ServiceError, AnswerCutOff) as error:
            self.pieces.put_nowait(error)  # only a reader needs to know it
        except Exception:  # our own mistake, so the user gets no details
            logger.exception("The draft failed")
            self.pieces.put_nowait(ServiceError(OUR_MISTAKE))

    async def read(self) -> AsyncIterator[Piece]:
        """Only once: first what is already written, and then the rest live."""
        while (piece := await self.pieces.get()) is not NO_MORE_PIECES:
            if isinstance(piece, Exception):
                raise piece
            yield piece

    async def drop(self) -> None:
        if not self.task.cancelling():  # it may be closing its connection already
            self.task.cancel()
        await asyncio.wait([self.task])
