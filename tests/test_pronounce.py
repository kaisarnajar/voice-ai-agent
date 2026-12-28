import pytest

from server.speaking.pronounce import SPOKEN_NAMES, fix_names, make_pattern
from server.speaking.speech_text import make_speakable


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("Run kubectl now.", "Run cube control now."),
        ("Kubectl is ready.", "cube control is ready."),
        ("Is it stdin or stdout?", "Is it standard in or standard out?"),
        ("Open .env, please.", "Open dot E N V, please."),
        ("Open config/.env.", "Open config/dot E N V."),
        ("Call asyncio.run here.", "Call async I O.run here."),
        ("It is Siobhan's (or Saoirse’s).", "It is Shi vaughn's (or Seersha’s)."),
    ],
)
def test_a_name_gets_its_spoken_spelling(written, spoken):
    assert fix_names(written) == spoken


@pytest.mark.parametrize(
    "text",
    [
        "Open my_kubectl.py, prod.env or .envrc.",
        "The env and the system are ready.",
        "KUBECTL and SIOBHAN are in capitals.",
        "Nginx, SQLite and C++ are said well.",
    ],
)
def test_only_the_exact_whole_name_is_changed(text):
    assert fix_names(text) == text


def test_the_longest_name_wins():
    pattern = make_pattern({"C": "see", "C++": "see plus", "C++ Lab": "the lab"})
    assert pattern.findall("C, C++ and C++ Lab.") == ["C", "C++", "C++ Lab"]


@pytest.mark.parametrize("spoken", SPOKEN_NAMES.values())
def test_a_spoken_spelling_is_not_changed_again(spoken):
    assert fix_names(spoken) == spoken


def test_a_name_in_markdown_is_found():
    assert make_speakable("- **`chmod`** in C#") == "C H mod in C sharp."


@pytest.mark.asyncio
async def test_the_page_and_the_memory_keep_the_name(
    ask, conversation, page, reply_with
):
    reply_with(["Use kubectl."])
    await ask()

    assert ("sentence", "Use kubectl.") in page.events
    assert ("play", b"Use cube control.") in page.events
    assert conversation.turn.answer.get_text_between(0, 1) == "Use cube control."
    assert conversation.memory.messages[-1]["content"] == "Use kubectl."
