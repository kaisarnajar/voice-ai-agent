import asyncio
from collections.abc import AsyncGenerator
from contextlib import aclosing

from server.errors import OUR_MISTAKE, ServiceError
from server.log import logger
from server.records.trace import Trace
from server.records.usage import Usage
from server.thinking.llm import AnswerCutOff, LanguageModel, LLMRequest, ToolRequest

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

    async def read(self) -> AsyncGenerator[Piece]:
        """Only once: first what is already written, and then the rest live."""
        while (piece := await self.pieces.get()) is not NO_MORE_PIECES:
            if isinstance(piece, Exception):
                raise piece
            yield piece

    async def drop(self) -> None:
        if not self.task.cancelling():  # it may be closing its connection already
            self.task.cancel()
        await asyncio.wait([self.task])


class Drafts:
    """Owns the drafts of a call, so that none of them stays open."""

    def __init__(self, language_model: LanguageModel, usage: Usage):
        self.language_model = language_model
        self.usage = usage
        self.waiting: Draft | None = None  # until its turn is confirmed
        self.dropped = 0  # since the last request
        self.closing_tasks: set[asyncio.Task] = set()

    def start(self, request: LLMRequest) -> None:
        if self.waiting and self.waiting.request == request:
            return
        self.drop()
        self.waiting = Draft(self.language_model, request)

    def drop(self) -> None:
        if self.waiting:
            task = asyncio.create_task(self.waiting.drop())
            self.closing_tasks.add(task)
            task.add_done_callback(self.closing_tasks.discard)
            self.waiting = None
            self.dropped += 1
            self.usage.wasted_drafts += 1

    async def close(self) -> None:
        self.drop()
        if self.closing_tasks:
            await asyncio.wait(self.closing_tasks)

    async def stream_reply(
        self, request: LLMRequest, trace: Trace
    ) -> AsyncGenerator[Piece]:
        """Goes on with the waiting draft, if it answers the same request."""
        draft = self.take(request)
        trace.dropped_drafts += self.dropped
        self.dropped = 0
        if draft:
            try:
                async with aclosing(draft.read()) as pieces:
                    async for piece in pieces:
                        trace.used_draft = True
                        yield piece
                return
            except ServiceError:
                if trace.used_draft:  # the user may have heard its first words
                    raise
                trace.dropped_drafts += 1
                self.usage.wasted_drafts += 1
            finally:
                await draft.drop()

        async with aclosing(self.language_model.stream_reply(request)) as pieces:
            async for piece in pieces:
                yield piece

    def take(self, request: LLMRequest) -> Draft | None:
        if self.waiting and self.waiting.request != request:
            self.drop()
        draft = self.waiting
        self.waiting = None
        return draft
