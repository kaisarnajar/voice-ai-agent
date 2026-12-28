import pytest

from server.call.page import Page
from server.thinking.llm import ToolCall, ToolRequest

WEATHER_CALL = ToolCall("call_1", "get_weather", {"city": "Pune"})
CANCEL_CALL = ToolCall("call_2", "cancel_order", {"order_id": "5678"})


@pytest.fixture
def page(browser):
    """The real one, because it leaves out what the browser shows already."""
    return Page(browser)


def get_texts(browser):
    messages = [m for m in browser.messages if m["type"] in ("activity", "sentence")]
    return [message["text"] for message in messages]


@pytest.mark.asyncio
async def test_the_page_shows_the_work_until_the_answer(ask, browser, reply_with):
    reply_with([ToolRequest("", [WEATHER_CALL])], ["It is clear."])
    await ask()
    assert get_texts(browser) == ["Checking the weather…", "", "It is clear."]


@pytest.mark.asyncio
async def test_an_action_is_shown_only_after_the_yes(
    ask, browser, stand_in, reply_with
):
    reply_with([ToolRequest("", [CANCEL_CALL])], ["It is cancelled."])
    await ask()
    question = "Shall I cancel order five six seven eight, the coffee maker?"
    assert get_texts(browser) == [question]

    browser.messages.clear()
    stand_in.question = "Yes."
    await ask()
    assert get_texts(browser) == ["Cancelling the order…", "", "It is cancelled."]


@pytest.mark.asyncio
async def test_a_new_turn_does_not_show_the_work_of_the_old_one(page, browser):
    await page.show_activity("Searching the web…")
    browser.messages.clear()
    await page.show_question("Hello?")
    assert browser.messages[0] == {"type": "activity", "text": ""}
