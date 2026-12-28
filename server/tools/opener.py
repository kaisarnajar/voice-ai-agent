import re
from pathlib import Path
from urllib.parse import urlsplit

from server.tools.programs import run_program
from server.tools.registry import Tool, ToolError, WrongInputError

APP_NAME = re.compile(r"\w[\w .&+-]*")  # never a path or an option


def ask_open_app(name: str) -> str:
    if not APP_NAME.fullmatch(name):
        raise ToolError("Give only the name of the app, for example Calculator.")
    return f"Shall I open the app {name}?"


async def open_app(name: str) -> dict:
    result = await run_program(["open", "-a", name], Path("/"))
    if not result["worked"]:
        raise WrongInputError(f"There is no app with the name {name}.")
    return {"status": "opened", "app": name}


def ask_open_page(url: str) -> str:
    host = find_host(url)
    is_home_page = urlsplit(url).path in ("", "/") and not urlsplit(url).query
    return f"Shall I open {'' if is_home_page else 'a page on '}{host}?"


async def open_page(url: str) -> dict:
    result = await run_program(["open", url], Path("/"))
    if not result["worked"]:
        raise ToolError("The page did not open.")
    return {"status": "opened", "url": url}


def find_host(url: str) -> str:
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        host = None
    # With an "@", the real host is not the one that people see first.
    if not host or parts.scheme not in ("http", "https") or "@" in parts.netloc:
        raise ToolError("Give a full web address, for example https://youtube.com.")
    return host.removeprefix("www.")


def create_open_tools() -> list[Tool]:
    return [
        Tool(
            name="open_app",
            description="Open an app on the user's Mac.",
            inputs={
                "name": {
                    "type": "string",
                    "description": "The name of the app, for example Calculator",
                }
            },
            run=open_app,
            activity="Opening the app…",
            only_reads=False,
            make_question=ask_open_app,
        ),
        Tool(
            name="open_web_page",
            description="Show a web page to the user, in the browser on their Mac.",
            inputs={
                "url": {
                    "type": "string",
                    "description": "The web address, for example https://youtube.com",
                }
            },
            run=open_page,
            activity="Opening the page…",
            only_reads=False,
            make_question=ask_open_page,
        ),
    ]
