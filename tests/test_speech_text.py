import pytest

from server.agent import APOLOGY
from server.speaking.speech_text import CODE_LINE, has_words, make_speakable
from server.speaking.spoken_answer import INTERRUPTED, SpokenAnswer
from server.thinking.llm import AnswerCutOff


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
        "Open a.b/my_page#top or a.b/_new_/*x*.",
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


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("- Green tea", "Green tea."),
        ("* **Tea**: hot", "Tea: hot."),
        ("• Is it hot?", "Is it hot?"),
        ('- He said "Hi."', 'He said "Hi."'),
        ("1. Sit down", "1. Sit down."),
        ("2) Rest!", "2) Rest!"),
        ("- 5 degrees", "- 5 degrees."),
        ("1.5 litres", "1.5 litres"),
        ("2024. That was long ago", "2024. That was long ago"),
        ("-5 degrees", "-5 degrees"),
    ],
)
def test_a_list_item_is_a_sentence(written, spoken):
    assert make_speakable(written) == spoken


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("**Hello there.", "Hello there."),
        ("How are you?**", "How are you?"),
        ("It is **very good.", "It is very good."),
        ("Yes, it is**.", "Yes, it is."),
        ("***Hello there.", "Hello there."),
        ("__Hello ~~there.", "Hello there."),
        ("Run `git status.", "Run git status."),
        ("2 ** 3 is 8, and 2**3 too.", "2 ** 3 is 8, and 2**3 too."),
        ("Use **kwargs.", "Use **kwargs."),
        ("5 * 3 is 15.", "5 * 3 is 15."),
    ],
)
def test_a_marker_without_its_partner_is_not_spoken(written, spoken):
    assert make_speakable(written) == spoken


CODE = "```python\nprint(1)\n\nprint(2)\n```"


@pytest.mark.asyncio
async def test_code_is_shown_and_remembered_but_not_spoken(
    ask, conversation, page, reply_with
):
    reply_with(["Here it is:\n``", "`python\nprint(1)\n\npri", "nt(2)\n```\nOkay?"])
    await ask()

    played = [event[1].decode() for event in page.events if event[0] == "play"]
    assert played == ["Here it is:", CODE_LINE, "Okay?"]
    assert ("sentence", CODE) in page.events
    memory = conversation.memory.messages[-1]["content"]
    assert memory == f"Here it is: {CODE} Okay?"

    answer = conversation.turn.answer  # each sentence sounds for 1 second
    assert answer.get_heard_text(1.0) == f"Here it is: {INTERRUPTED}"
    assert answer.get_heard_text(1.5) == f"Here it is: {CODE} {INTERRUPTED}"
    assert answer.get_text_between(1.2, 1.8) == CODE_LINE
    assert answer.is_asking(2.5)


@pytest.mark.asyncio
@pytest.mark.parametrize("is_cut_off", [True, False])
async def test_code_that_never_ends_is_shown(
    ask, conversation, page, stand_in, monkeypatch, is_cut_off
):
    async def stream_reply(request):
        yield "```python\nprint(1). pri"
        if is_cut_off:
            raise AnswerCutOff

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    await ask()

    assert ("play", CODE_LINE.encode()) in page.events
    memory = conversation.memory.messages[-1]["content"]
    assert memory == "```python\nprint(1). pri"
