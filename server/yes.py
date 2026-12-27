import re

from server.overlap import split_into_words

YES = re.compile(
    r"\b(yes|yeah|yep|yup|sure|ok|okay|alright|absolutely|definitely|of course"
    r"|go ahead|do it|please do|i confirm)\b"
)
WORDS_AROUND_YES = {
    "ahead", "and", "app", "change", "command", "confirm", "course", "do", "file",
    "go", "good", "i", "it", "just", "note", "now", "of", "oh", "open", "page",
    "please", "run", "save", "sounds", "thank", "thanks", "that", "the", "this",
    "uh", "um", "well", "write", "you",
}  # fmt: skip


def is_clear_yes(text: str) -> bool:
    """Any other word, as in "yes, but later", makes it unclear."""
    text = text.lower()
    if "?" in text or not YES.search(text):
        return False
    other_words = split_into_words(YES.sub(" ", text))
    return all(word in WORDS_AROUND_YES for word in other_words)
