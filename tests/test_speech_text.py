import pytest

from server.speech_text import make_speakable
from server.spoken_answer import SpokenAnswer


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("I like C#.", "I like C sharp."),
        ("Is it in F# minor?", "Is it in F sharp minor?"),
        ("C# and F# are different.", "C sharp and F sharp are different."),
        ("The moon has no air.", "The moon has no air."),
        ("Look for #C or ABC#.", "Look for #C or ABC#."),
        ("", ""),
    ],
)
def test_a_sharp_is_spoken_as_a_word(written, spoken):
    assert make_speakable(written) == spoken


@pytest.mark.asyncio
async def test_only_the_voice_gets_the_spoken_form(ask, conversation, page, reply_with):
    reply_with(["I like C#."])
    await ask()

    assert ("sentence", "I like C#.") in page.events
    assert ("play", b"I like C sharp.") in page.events
    assert conversation.memory.messages[-1]["content"] == "I like C#."


def test_an_echo_is_compared_with_the_spoken_form():
    answer = SpokenAnswer()
    answer.sentences = ["I like C#."]
    assert answer.get_text_between(0, 1) == "I like C sharp."
