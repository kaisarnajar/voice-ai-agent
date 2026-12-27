import os
from collections.abc import Iterator
from pathlib import Path

from server.tools.registry import ToolError

MOST_FILES = 50
MOST_MATCHES = 20
MOST_LETTERS = 4000  # of one file, so the model can answer fast
MOST_SPOKEN_WORDS = 25
LONGEST_LINE = 200  # letters
LARGEST_SEARCHED_FILE = 1_000_000  # bytes
SECRET_ENDINGS = {".key", ".pem"}
SKIPPED_FOLDERS = {"node_modules", "__pycache__"}


class Workspace:
    """The only folder that the agent may use."""

    def __init__(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        self.folder = folder.resolve()

    def find_path(self, name: str) -> Path:
        # resolve() follows ".." and links, so nothing can lead outside.
        path = (self.folder / name).resolve()
        if not path.is_relative_to(self.folder):
            raise ToolError("You may only use files inside the workspace folder.")
        if is_private(path.relative_to(self.folder)):
            raise ToolError("Hidden and secret files are not allowed.")
        return path

    def find_file(self, name: str) -> Path:
        path = self.find_path(name)
        if not path.is_file():
            raise ToolError(f"There is no file {name}. Look for the right name first.")
        return path

    def list_files(self, folder: str) -> dict:
        path = self.find_path(folder)
        if not path.is_dir():
            raise ToolError(f"There is no folder {folder}.")
        names = []
        for entry in sorted(path.iterdir()):
            if not is_private(Path(entry.name)):
                names.append(f"{entry.name}/" if entry.is_dir() else entry.name)
        return {"files": names[:MOST_FILES], "count": len(names)}

    def find_files(self, words: str) -> dict:
        wanted = simplify(words).split()
        found = []
        for path in self.walk():
            name = str(path.relative_to(self.folder))
            if all(word in simplify(name) for word in wanted):
                found.append(name)
        return {"files": found[:MOST_FILES], "count": len(found)}

    def read_file(self, path: str) -> dict:
        text = read_text(self.find_file(path))
        return {"text": text[:MOST_LETTERS], "is_complete": len(text) <= MOST_LETTERS}

    def search_files(self, text: str) -> dict:
        matches = []
        for path in self.walk():
            for number, line in find_lines(path, text):
                name = str(path.relative_to(self.folder))
                matches.append({"file": name, "line": number, "text": line})
                if len(matches) == MOST_MATCHES:
                    return {"matches": matches, "is_complete": False}
        return {"matches": matches, "is_complete": True}

    def ask_write(self, path: str, text: str) -> str:
        target = self.find_path(path)
        if target.is_dir():
            raise ToolError(f"{path} is a folder.")
        action = "replace the file" if target.exists() else "save a new file"
        return f"Shall I {action}, {path}, with this text: {shorten(text)}?"

    def write_file(self, path: str, text: str) -> dict:
        target = self.find_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return {"status": "saved", "path": path}

    def ask_edit(self, path: str, old_text: str, new_text: str) -> str:
        self.find_edit(path, old_text)
        if not new_text:
            return f"Shall I remove this from {path}: {shorten(old_text)}?"
        if new_text.startswith(old_text):
            added_text = new_text.removeprefix(old_text)
            return f"Shall I add this to {path}: {shorten(added_text)}?"
        change = f"{shorten(old_text)}, to: {shorten(new_text)}"
        return f"Shall I change this in {path}: {change}?"

    def edit_file(self, path: str, old_text: str, new_text: str) -> dict:
        target, text = self.find_edit(path, old_text)
        target.write_text(text.replace(old_text, new_text), encoding="utf-8")
        return {"status": "changed", "path": path}

    def find_edit(self, path: str, old_text: str) -> tuple[Path, str]:
        target = self.find_file(path)
        text = read_text(target)
        if not old_text or text.count(old_text) != 1:
            raise ToolError(
                "The old text must be in the file exactly once. Read the file first."
            )
        return target, text

    def walk(self) -> Iterator[Path]:
        for folder, folder_names, file_names in os.walk(self.folder):
            folder_names[:] = sorted(
                name
                for name in folder_names
                if not is_private(Path(name)) and name not in SKIPPED_FOLDERS
            )
            for name in sorted(file_names):
                path = Path(folder, name)
                if not is_private(Path(name)) and not path.is_symlink():
                    yield path


def is_private(path: Path) -> bool:
    is_hidden = any(part.startswith(".") for part in path.parts)
    return is_hidden or path.suffix.lower() in SECRET_ENDINGS


def simplify(text: str) -> str:
    """The user says "shopping list" for shopping-list.txt."""
    letters = [letter if letter.isalnum() else " " for letter in text.lower()]
    return "".join(letters)


def shorten(text: str) -> str:
    """Short enough to be read aloud."""
    words = text.strip(" .\n").split()
    start = " ".join(words[:MOST_SPOKEN_WORDS])
    hidden_words = len(words) - MOST_SPOKEN_WORDS
    return f"{start}, and {hidden_words} more words" if hidden_words > 0 else start


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ToolError(f"{path.name} is not a text file.") from None
    except OSError:
        raise ToolError(f"{path.name} cannot be read.") from None


def find_lines(path: Path, text: str) -> Iterator[tuple[int, str]]:
    try:
        if path.stat().st_size > LARGEST_SEARCHED_FILE:
            return
        lines = read_text(path).splitlines()
    except (ToolError, OSError):
        return  # it has no text to search
    for number, line in enumerate(lines, start=1):
        if text.lower() in line.lower():
            yield number, line.strip()[:LONGEST_LINE]
