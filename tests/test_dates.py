import pytest

from server.speaking.dates import name_months
from server.speaking.speech_text import SpeechRules


@pytest.mark.parametrize(
    ("written", "day_first", "month_first"),
    [
        ("03/04/2026", "3 April 2026", "4 March 2026"),
        ("3.4.2026", "3 April 2026", "4 March 2026"),
        ("03-04-2026", "3 April 2026", "4 March 2026"),
        ("15/09/2026", "15 September 2026", "15 September 2026"),
        ("09/15/2026", "15 September 2026", "15 September 2026"),
        ("2026-09-05", "5 September 2026", "5 September 2026"),
        ("2026/09/05", "5 September 2026", "5 September 2026"),
        ("29/02/2028", "29 February 2028", "29 February 2028"),
    ],
)
def test_the_month_gets_its_name(written, day_first, month_first):
    assert name_months(f"It is {written}.", "dmy") == f"It is {day_first}."
    assert name_months(f"It is {written}.", "mdy") == f"It is {month_first}."


def test_each_date_in_a_sentence_is_named():
    text = "From 01/02/2026 to 2026-02-05 (or 06/02/2026)?"
    spoken = "From 1 February 2026 to 5 February 2026 (or 6 February 2026)?"
    assert name_months(text, "dmy") == spoken


@pytest.mark.parametrize("date_order", ["dmy", "mdy"])
@pytest.mark.parametrize(
    "text",
    [
        "31/02/2026",
        "45/12/2026",
        "29/02/2026",
        "00/01/2026",
        "2026-13-01",
        "3/4/26",
        "03/04-2026",
        "Take 1/2 a cup, 24/7.",
        "Use version 1.2.3 or 2026.10.12 at 192.168.10.12.",
        "Call 12-10-5678 or +1-10-12-2026.",
        "Order #10-12-2026 or A-10-12-2026.",
        "Open https://a.b/2026/09/15 or https://a.b/2026-09-15/news?day=03/04/2026.",
        "Open 2026-09-15.txt or notes_2026-09-15 or 03-04-2026.pdf.",
        "2026-09-15T10:30",
        "It is 15 September 2026.",
    ],
)
def test_other_numbers_are_not_changed(text, date_order):
    assert name_months(text, date_order) == text


@pytest.mark.asyncio
async def test_the_voice_and_the_echo_check_use_our_order(
    ask, conversation, page, reply_with, services
):
    services.speech_rules = SpeechRules(date_order="mdy")
    reply_with(["Is it **03/04/2026**?"])
    await ask()

    assert ("sentence", "Is it **03/04/2026**?") in page.events
    assert ("play", b"Is it 4 March 2026?") in page.events
    assert conversation.turn.answer.get_text_between(0, 1) == "Is it 4 March 2026?"
    assert conversation.memory.messages[-1]["content"] == "Is it **03/04/2026**?"
