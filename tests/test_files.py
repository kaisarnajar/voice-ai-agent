import pytest

from server.thinking.llm import ToolCall
from server.tools.files import create_reading_tools, create_writing_tools
from server.tools.registry import ToolError, ToolRegistry
from server.tools.runner import ToolRunner
from server.tools.timers import Timers
from server.tools.toolbox import create_tools
from server.tools.workspace import MOST_LETTERS, MOST_MATCHES


@pytest.fixture
def folder(workspace):
    folder = workspace.folder
    (folder / "notes").mkdir()
    (folder / "notes" / "shopping-list.txt").write_text("Milk\nBread\n")
    (folder / "plan.md").write_text("Buy milk on Monday")
    (folder / ".env").write_text("SECRET=milk")
    (folder / "server.key").write_text("milk")
    (folder / "photo.jpg").write_bytes(b"\xff\xd8milk")
    return folder


def test_a_folder_is_listed_without_private_files(workspace, folder):
    files = ["notes/", "photo.jpg", "plan.md"]
    assert workspace.list_files(".") == {"files": files, "count": 3}
    assert workspace.list_files("notes")["files"] == ["shopping-list.txt"]


@pytest.mark.parametrize("words", ["shopping list", "Shopping", "list notes"])
def test_a_file_is_found_by_the_words_people_say(workspace, folder, words):
    found = ["notes/shopping-list.txt"]
    assert workspace.find_files(words) == {"files": found, "count": 1}


def test_a_file_is_read(workspace, folder):
    text = {"text": "Milk\nBread\n", "is_complete": True}
    assert workspace.read_file("notes/shopping-list.txt") == text


def test_only_the_start_of_a_long_file_is_read(workspace, folder):
    (folder / "long.txt").write_text("a" * (MOST_LETTERS + 1))
    answer = workspace.read_file("long.txt")
    assert answer == {"text": "a" * MOST_LETTERS, "is_complete": False}


def test_a_text_is_found_in_all_readable_files(workspace, folder):
    assert workspace.search_files("MILK") == {
        "matches": [
            {"file": "plan.md", "line": 1, "text": "Buy milk on Monday"},
            {"file": "notes/shopping-list.txt", "line": 1, "text": "Milk"},
        ],
        "is_complete": True,
    }


def test_a_search_stops_after_enough_matches(workspace, folder):
    (folder / "many.txt").write_text("tea\n" * 100)
    answer = workspace.search_files("tea")
    assert len(answer["matches"]) == MOST_MATCHES
    assert not answer["is_complete"]


@pytest.mark.parametrize(
    ("path", "problem"),
    [
        ("../secret.txt", "only use files inside"),
        ("/etc/passwd", "only use files inside"),
        ("notes/../../secret.txt", "only use files inside"),
        ("link.txt", "only use files inside"),
        (".env", "Hidden and secret"),
        ("notes/../.env", "Hidden and secret"),
        ("server.key", "Hidden and secret"),
        ("photo.jpg", "not a text file"),
        ("notes", "no file"),
        ("missing.txt", "no file"),
    ],
)
def test_other_files_cannot_be_read(workspace, folder, path, problem):
    secret = folder.parent / "secret.txt"
    secret.write_text("secret milk")
    (folder / "link.txt").symlink_to(secret)
    with pytest.raises(ToolError, match=problem):
        workspace.read_file(path)
    assert "secret" not in str(workspace.search_files("milk"))


@pytest.mark.asyncio
async def test_the_model_can_use_the_files(workspace, folder):
    runner = ToolRunner(ToolRegistry(create_reading_tools(workspace)))
    result = await runner.run(ToolCall("call_1", "read_file", {"path": "plan.md"}))
    assert result.content["text"] == "Buy milk on Monday"


def test_without_a_workspace_there_are_no_file_tools(services, workspace):
    assert create_tools(services, Timers(None), print).find("read_file") is None
    services.workspace = workspace
    assert create_tools(services, Timers(None), print).find("read_file")


def test_a_new_file_is_saved(workspace):
    question = workspace.ask_write("notes/tea.txt", "Green\ntea")
    assert question == (
        "Shall I save a new file, notes/tea.txt, with this text: Green tea?"
    )
    assert not (workspace.folder / "notes").exists()
    workspace.write_file("notes/tea.txt", "Green\ntea")
    assert (workspace.folder / "notes" / "tea.txt").read_text() == "Green\ntea"


def test_the_question_says_that_a_file_is_replaced(workspace, folder):
    question = workspace.ask_write("plan.md", "word " * 30)
    assert question.startswith("Shall I replace the file, plan.md")
    assert question.endswith("word, and 5 more words?")


def test_one_part_of_a_file_is_changed(workspace, folder):
    question = workspace.ask_edit("plan.md", "Monday", "Friday")
    assert question == "Shall I change this in plan.md: Monday, to: Friday?"
    workspace.edit_file("plan.md", "Monday", "Friday")
    assert (folder / "plan.md").read_text() == "Buy milk on Friday"

    question = workspace.ask_edit("plan.md", "Friday", "Friday.\nBuy tea.")
    assert question == "Shall I add this to plan.md: Buy tea?"

    question = workspace.ask_edit("plan.md", " on Friday", "")
    assert question == "Shall I remove this from plan.md: on Friday?"


@pytest.mark.parametrize("old_text", ["", "Sunday", "m"])
def test_an_unclear_change_is_refused(workspace, folder, old_text):
    (folder / "plan.md").write_text("milk, more milk")
    for change in (workspace.ask_edit, workspace.edit_file):
        with pytest.raises(ToolError, match="exactly once"):
            change("plan.md", old_text, "x")
    assert (folder / "plan.md").read_text() == "milk, more milk"


@pytest.mark.parametrize("path", ["../x.txt", "/tmp/x.txt", ".env", ".git/config", "."])
def test_other_places_cannot_be_written(workspace, folder, path):
    with pytest.raises(ToolError):
        workspace.ask_write(path, "text")


def test_every_writing_tool_asks_first(workspace):
    for tool in create_writing_tools(workspace):
        assert tool.make_question
        assert not tool.only_reads
