import pytest

from server.agent import APOLOGY
from server.thinking.llm import AnswerCutOff


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("pieces", "is_cut_off", "answer"),
    [
        ([], False, APOLOGY),
        ([" ", "\n"], False, APOLOGY),
        (["One. Two. Thr"], True, "One. Two."),
        (["The Moon is ab"], True, APOLOGY),
        ([], True, APOLOGY),
        (["One. ", "Two"], False, "One. Two"),
    ],
)
async def test_the_answer_ends_well(
    ask, conversation, page, stand_in, monkeypatch, pieces, is_cut_off, answer
):
    async def stream_reply(request):
        for piece in pieces:
            yield piece
        if is_cut_off:
            raise AnswerCutOff

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    await ask()

    shown = [event[1] for event in page.events if event[0] == "sentence"]
    spoken = [event[1].decode() for event in page.events if event[0] == "play"]
    assert " ".join(shown) == answer
    assert spoken == shown
    assert {"first_words", "first_sentence", "first_audio"} <= page.marks.keys()
    assert conversation.memory.messages[-1] == {"role": "assistant", "content": answer}
