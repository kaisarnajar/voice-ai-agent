import pytest

from server.speaking.speech_text import make_speakable


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("my_name@example.com", "my underscore name at example dot com"),
        ("_a_@example.com", "_a underscore at example dot com"),
        ("first.last@example.co.uk", "first dot last at example dot co dot uk"),
        ("tea-shop+new@example.com", "tea dash shop plus new at example dot com"),
        ("https://example.com/my_page?id=5", "example dot com"),
        ("https://www.example.com", "example dot com"),
        ("www.example.com/a", "example dot com"),
        ("https://docs.example.com:8000/#top", "docs dot example dot com"),
        ("https://example.com/2026-09-15/$5-10/C#/🎉", "example dot com"),
    ],
)
def test_an_address_is_spoken_clearly(written, spoken):
    assert make_speakable(f"Use {written}.") == f"Use {spoken}."
    assert make_speakable(f"Is it {written}, or not?") == f"Is it {spoken}, or not?"


@pytest.mark.parametrize(
    "written",
    [
        "**a_b@example.com**",
        "_a_b@example.com_",
        "`a_b@example.com`",
        "[a_b@example.com](mailto:a_b@example.com)",
    ],
)
def test_the_markdown_around_an_address_is_removed(written):
    assert make_speakable(f"Use {written}.") == "Use a underscore b at example dot com."


def test_the_markdown_around_a_link_is_removed():
    text = "Open **https://example.com/a_b** or (https://example.com/c)."
    assert make_speakable(text) == "Open example dot com or (example dot com)."


@pytest.mark.parametrize("text", ["Open example.com/help.", "Say hi @anna.", "Me @ 5."])
def test_other_text_with_dots_and_signs_is_not_changed(text):
    assert make_speakable(text) == text


@pytest.mark.asyncio
async def test_the_page_and_the_memory_keep_the_address(
    ask, conversation, page, reply_with
):
    written = "Write to my_name@example.com."
    reply_with([written])
    await ask()

    spoken = "Write to my underscore name at example dot com."
    assert ("sentence", written) in page.events
    assert ("play", spoken.encode()) in page.events
    assert conversation.turn.answer.get_text_between(0, 1) == spoken
    assert conversation.memory.messages[-1]["content"] == written
