import pytest

from server.speech_text import has_words, make_speakable
from server.spoken_answer import INTERRUPTED, SpokenAnswer
from server.turn import APOLOGY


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


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("This is **very** good.", "This is very good."),
        ("**Note:** it is *not* ready.", "Note: it is not ready."),
        ("It is __very__ and _really_ good.", "It is very and really good."),
        ("***Both*** and **one *inside* it**.", "Both and one inside it."),
        ("It costs ~~ten~~ nine.", "It costs ten nine."),
        ("Run `git status` now.", "Run git status now."),
        ("See [the guide](https://a.b/my_page).", "See the guide."),
        ("See [tea](https://a.b/tea_(drink)) here.", "See tea here."),
        ("![A red cup](https://a.b/cup.png)", "A red cup"),
        ("## Green tea", "Green tea"),
        ("> **Tea** is good.", "Tea is good."),
        ("Well done! 🎉", "Well done!"),
        ("Good 👍🏽 work 👩‍💻.", "Good work."),
        ("❤️ Step 1️⃣", "Step 1"),
        ("**C#** is a language.", "C sharp is a language."),
    ],
)
def test_the_voice_gets_no_markdown(written, spoken):
    assert make_speakable(written) == spoken


@pytest.mark.parametrize(
    "text",
    [
        "Use snake_case and my_file.py here.",
        "5 > 3 and 2 * 3 = 6 and 2 * 3 * 4 = 24.",
        "2*3*4 is 24, and 2**3 is 8.",
        "It takes *args and **kwargs.",
        "Open https://a.b/my_page#top or https://a.b/_new_/*x*.",
        "#1 costs $5* at 20°C.",
        "Play a C♯ now.",
        "यह क्‍या है?",
    ],
)
def test_other_text_is_not_damaged(text):
    assert make_speakable(text) == text


@pytest.mark.parametrize("text", ["**", "---", "***", "🎉", "[](https://a.b)", "", "?"])
def test_there_is_nothing_to_say(text):
    assert not has_words(make_speakable(text))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("pieces", "spoken"),
    [
        (["---\n", "One. ", "Two."], ["One.", "Two."]),
        (["One.\n", "---\n", "Two."], ["One.", "Two."]),
        (["One. ", "Two. ", "🎉"], ["One.", "Two."]),
        (["🎉"], [APOLOGY]),
    ],
)
async def test_a_sentence_without_words_is_only_shown(
    ask, conversation, page, reply_with, pieces, spoken
):
    reply_with(pieces)
    await ask()

    shown = [event[1] for event in page.events if event[0] == "sentence"]
    played = [event[1].decode() for event in page.events if event[0] == "play"]
    answer = conversation.turn.answer
    assert len(shown) == len(spoken) + 1
    assert played == answer.sentences == spoken
    assert len(answer.sentence_ends) == len(spoken)
    assert conversation.memory.messages[-1]["content"] == " ".join(spoken)


@pytest.mark.asyncio
async def test_positions_are_right_after_a_sentence_without_words(
    ask, conversation, reply_with
):
    reply_with(["---\n", "One. ", "**Two?** ", "🎉"])
    await ask()

    answer = conversation.turn.answer  # each sentence sounds for 1 second
    assert answer.get_heard_text(1.0) == f"One. {INTERRUPTED}"
    assert answer.get_text_between(1.5, 2) == "Two?"
    assert answer.is_asking(1.5)
    assert not answer.is_asking(0.5)
