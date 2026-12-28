from typing import Protocol
from urllib.parse import urlsplit

from server.records.usage import Usage
from server.tools.registry import Tool, ToolError


class Web(Protocol):
    """What every way to search the web must be able to do."""

    async def search(self, question: str) -> dict: ...

    async def read_page(self, url: str, question: str) -> dict: ...

    def count_in(self, usage: Usage) -> "Web": ...


class WebVisitor:
    """Opens only pages that a search has found, so no text can send us elsewhere."""

    def __init__(self, web: Web):
        self.web = web
        self.found_urls: set[str] = set()

    async def search(self, question: str) -> dict:
        result = await self.web.search(question)
        self.found_urls.update(source["url"] for source in result["sources"])
        return result

    async def read_page(self, url: str, question: str) -> dict:
        if url not in self.found_urls and not is_home_page(url):
            raise ToolError("Search first, and then use an address from the result.")
        return await self.web.read_page(url, question)


def is_home_page(url: str) -> bool:
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    is_plain = parts.path in ("", "/") and not parts.query and not parts.fragment
    is_safe = parts.scheme == "https" and "@" not in parts.netloc
    return bool(parts.hostname) and is_plain and is_safe


def create_web_tools(web: Web) -> list[Tool]:
    visitor = WebVisitor(web)
    question = {"type": "string", "description": "What the user wants to know"}
    return [
        Tool(
            name="search_web",
            description=(
                "Search the web for news, results, prices and other facts that change, "
                "or when the user asks you to look something up. "
                "Not for the weather or for orders. "
                "Name the source in your answer, for example: according to the BBC."
            ),
            inputs={"question": question},
            run=visitor.search,
            activity="Searching the web…",
            time_limit=20.0,
            is_slow=True,
        ),
        Tool(
            name="read_web_page",
            description=(
                "Read one web page and answer a question about it. "
                "Use an address from search_web, or the home page of a site."
            ),
            inputs={
                "url": {
                    "type": "string",
                    "description": "The full address, for example https://bbc.com",
                },
                "question": question,
            },
            run=visitor.read_page,
            activity="Reading a web page…",
            time_limit=20.0,
            is_slow=True,
        ),
    ]
