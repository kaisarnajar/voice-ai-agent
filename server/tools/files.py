import asyncio
from collections.abc import Awaitable, Callable
from functools import partial

from server.tools.registry import Tool
from server.tools.workspace import Workspace

PATH = {
    "type": "string",
    "description": "The path inside the workspace folder, for example notes/tea.txt",
}


def create_reading_tools(workspace: Workspace) -> list[Tool]:
    return [
        Tool(
            name="list_files",
            description="List the files and folders in one folder of the workspace.",
            inputs={
                "folder": {
                    "type": "string",
                    "description": 'The folder, for example notes, or "." for the top',
                }
            },
            run=in_thread(workspace.list_files),
            activity="Looking at your files…",
        ),
        Tool(
            name="find_files",
            description="Find files in the workspace by words in their name.",
            inputs={
                "words": {
                    "type": "string",
                    "description": "Words of the name, for example shopping list",
                }
            },
            run=in_thread(workspace.find_files),
            activity="Looking for a file…",
        ),
        Tool(
            name="read_file",
            description=(
                "Read a text file or a note in the workspace. "
                "If you do not know the exact path, use find_files first."
            ),
            inputs={"path": PATH},
            run=in_thread(workspace.read_file),
            activity="Reading a file…",
        ),
        Tool(
            name="search_files",
            description="Find the lines in all workspace files that contain a text.",
            inputs={
                "text": {"type": "string", "description": "One word or a short text"}
            },
            run=in_thread(workspace.search_files),
            activity="Searching your files…",
        ),
    ]


def create_writing_tools(workspace: Workspace) -> list[Tool]:
    return [
        Tool(
            name="write_file",
            description=(
                "Save a text file or a note in the workspace. "
                "It replaces the whole file if it exists. "
                "To change a part of a file, use edit_file."
            ),
            inputs={
                "path": PATH,
                "text": {"type": "string", "description": "The whole text"},
            },
            run=in_thread(workspace.write_file),
            activity="Saving the file…",
            only_reads=False,
            make_question=workspace.ask_write,
        ),
        Tool(
            name="edit_file",
            description=(
                "Change one part of a text file in the workspace. "
                "Read the file first, so that the old text is exactly right. "
                "To add a line, repeat the line before it in the new text."
            ),
            inputs={
                "path": PATH,
                "old_text": {
                    "type": "string",
                    "description": "The part to replace. It must be there only once",
                },
                "new_text": {
                    "type": "string",
                    "description": "The text in its place. Empty: remove the old text",
                },
            },
            run=in_thread(workspace.edit_file),
            activity="Changing the file…",
            only_reads=False,
            make_question=workspace.ask_edit,
        ),
    ]


def in_thread(function: Callable[..., dict]) -> Callable[..., Awaitable[dict]]:
    # A slow disk must not stop the voice.
    return partial(asyncio.to_thread, function)
