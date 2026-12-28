import asyncio
import gc

import pytest

from server.errors import OUR_MISTAKE, ServiceError
from server.thinking.llm import AnswerCutOff, LLMRequest, ToolCall, ToolRequest
from server.thinking.speculation import Draft

REQUEST = LLMRequest([], [])
TOOL_REQUEST = ToolRequest("", [ToolCall("call_1", "cancel_order", {})])


class SlowModel:
    """It writes a piece only when the test gives it one."""

    def __init__(self):
        self.pieces = asyncio.Queue()
        self.requests = 0
        self.open_streams = 0

    async def stream_reply(self, request):
        self.requests += 1
        self.open_streams += 1
        try:
            while (piece := await self.pieces.get()) is not None:
                if isinstance(piece, Exception):
                    raise piece
                yield piece
        finally:
            await asyncio.sleep(0.01)  # closing a connection takes a moment
            self.open_streams -= 1

    async def write(self, *pieces):
        for piece in pieces:
            self.pieces.put_nowait(piece)
        await asyncio.sleep(0.02)


@pytest.fixture
def model():
    return SlowModel()


@pytest.mark.asyncio
async def test_a_reader_gets_the_written_pieces_and_then_the_rest(model):
    draft = Draft(model, REQUEST)
    await model.write("One", " two")
    reader = draft.read()
    assert [await anext(reader), await anext(reader)] == ["One", " two"]

    next_piece = asyncio.create_task(anext(reader))
    await model.write(" three")
    assert next_piece.done()
    await model.write(TOOL_REQUEST, None)
    assert await next_piece == " three"
    assert [piece async for piece in reader] == [TOOL_REQUEST]
    assert model.requests == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "seen_error"),
    [
        (ServiceError("Too slow."), ServiceError("Too slow.")),
        (AnswerCutOff(), AnswerCutOff()),
        (KeyError("text"), ServiceError(OUR_MISTAKE)),
    ],
)
async def test_a_reader_sees_that_the_draft_failed(model, error, seen_error):
    draft = Draft(model, REQUEST)
    await model.write("One", error)
    reader = draft.read()
    assert await anext(reader) == "One"
    with pytest.raises(type(seen_error)) as caught:
        await anext(reader)
    assert str(caught.value) == str(seen_error)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "pieces", [[], ["One"], ["One", None], [ServiceError("Too slow.")]]
)
async def test_a_dropped_draft_leaves_nothing_open(model, caplog, pieces):
    draft = Draft(model, REQUEST)
    await model.write(*pieces)
    await asyncio.gather(draft.drop(), draft.drop())
    await draft.drop()
    assert model.requests == 1
    assert model.open_streams == 0
    assert draft.task.done()

    del draft
    gc.collect()  # asyncio complains now about an error that nobody has seen
    assert caplog.text == ""


@pytest.mark.asyncio
async def test_a_draft_that_is_dropped_at_once_asks_nothing(model):
    await Draft(model, REQUEST).drop()
    assert model.requests == 0


@pytest.mark.asyncio
async def test_a_drop_finishes_even_when_its_owner_is_cancelled(model):
    draft = Draft(model, REQUEST)
    await model.write("One")
    owner = asyncio.create_task(draft.drop())
    await asyncio.sleep(0)
    owner.cancel()
    await asyncio.wait([owner, draft.task])
    assert owner.cancelled()
    assert model.open_streams == 0


@pytest.mark.asyncio
async def test_a_draft_changes_nothing_in_the_conversation(conversation, reply_with):
    reply_with(["Okay.", TOOL_REQUEST])
    waiting_call = ToolCall("call_0", "cancel_order", {})
    conversation.tool_runner.confirmation.waiting_call = waiting_call
    conversation.draft_answer("Cancel another order.")
    draft = conversation.drafts.waiting
    assert [piece async for piece in draft.read()] == ["Okay.", TOOL_REQUEST]

    assert conversation.tool_runner.confirmation.waiting_call is waiting_call
    assert conversation.tool_runner.confirmation.question == ""
    assert conversation.memory.messages == []
    assert conversation.turn is None
