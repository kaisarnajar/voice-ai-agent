import pytest

from server.tools import opener
from server.tools.registry import ToolError


@pytest.fixture
def programs(monkeypatch):
    """Nothing really opens during the tests."""
    started = []

    async def run_program(arguments, folder):
        started.append(arguments)
        return {"worked": "Missing" not in arguments}

    monkeypatch.setattr(opener, "run_program", run_program)
    return started


@pytest.mark.asyncio
async def test_an_app_opens(programs):
    assert opener.ask_open_app("Visual Studio Code") == (
        "Shall I open the app Visual Studio Code?"
    )
    await opener.open_app("Calculator")
    assert programs == [["open", "-a", "Calculator"]]


@pytest.mark.asyncio
async def test_a_missing_app_is_explained(programs):
    with pytest.raises(ToolError, match="no app with the name Missing"):
        await opener.open_app("Missing")


@pytest.mark.parametrize("name", ["", "/tmp/bad.app", "../bad", "-n", "a\nb", "a;b"])
def test_only_a_name_is_accepted(name):
    with pytest.raises(ToolError):
        opener.ask_open_app(name)


@pytest.mark.asyncio
async def test_a_page_opens(programs):
    await opener.open_page("https://youtube.com")
    assert programs == [["open", "https://youtube.com"]]


@pytest.mark.parametrize(
    ("url", "question"),
    [
        ("https://www.youtube.com/", "Shall I open youtube.com?"),
        ("https://example.com/tea", "Shall I open a page on example.com?"),
        ("https://example.com?q=tea", "Shall I open a page on example.com?"),
    ],
)
def test_the_question_names_the_site(url, question):
    assert opener.ask_open_page(url) == question


@pytest.mark.parametrize(
    "url",
    ["", "youtube.com", "file:///etc/passwd", "https://", "https://bank.com@bad.com"]
    + ["javascript:alert(1)", "https://[bad"],
)
def test_other_addresses_are_refused(url):
    with pytest.raises(ToolError):
        opener.ask_open_page(url)
