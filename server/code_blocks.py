import re

# The first line of a block, as in "```python", maybe after "Here it is:".
FIRST_LINE = re.compile(r"(?:^|(?<=\s))(`{3,}|~{3,})[^`\n]*\n")


def is_code_block(text: str) -> bool:
    return FIRST_LINE.match(text) is not None


def find_code_end(text: str, first_line: re.Match[str]) -> int | None:
    marks = first_line[1]
    last_line = re.compile(rf"^[ \t]*{marks}[ \t]*\n", re.MULTILINE)
    match = last_line.search(text, first_line.end())
    return match.end() if match else None
