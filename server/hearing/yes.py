import re

from server.hearing.overlap import split_into_words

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


def is_clear_yes(text: str, action: str = "") -> bool:
    """Any other word, as in "yes, but later", makes it unclear."""
    text = text.lower()
    if "?" in text or not YES.search(text):
        return False
    other_words = split_into_words(YES.sub(" ", text))
    # "Yes, cancel it" is clear for cancel_order, but not for write_file.
    allowed_words = WORDS_AROUND_YES | set(action.split("_"))
    return all(word in allowed_words for word in other_words)
