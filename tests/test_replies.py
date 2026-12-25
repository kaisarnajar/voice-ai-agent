"""Tests for answers that are empty or cut off. The turn still ends normally."""

import pytest

from server.llm import AnswerCutOff
from server.pipeline import APOLOGY

AUDIO = bytes(640)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("pieces", "is_cut_off", "answer"),
    [
        ([], False, APOLOGY),
        ([" ", "\n"], False, APOLOGY),
        (["One. Two. Thr"], True, "One. Two."),  # the unfinished part is left out
        (["The Moon is ab"], True, APOLOGY),
        ([], True, APOLOGY),
        (["One. ", "Two"], False, "One. Two"),  # a normal answer stays complete
    ],
)
async def test_the_answer_ends_well(
    conversation, page, stand_in, monkeypatch, pieces, is_cut_off, answer
):
    async def stream_reply(messages):
        for piece in pieces:
            yield piece
        if is_cut_off:
            raise AnswerCutOff

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    await conversation.run_turn(AUDIO, page)

    shown = [event[1] for event in page.events if event[0] == "sentence"]
    spoken = [event[1].decode() for event in page.events if event[0] == "play"]
    assert " ".join(shown) == answer
    assert spoken == shown
    # The timing bar needs these, also when Claude sent nothing.
    assert {"first_words", "first_sentence", "first_audio"} <= page.marks.keys()
    # The next request to the language model needs a text that is not empty.
    assert conversation.messages[-1] == {"role": "assistant", "content": answer}
