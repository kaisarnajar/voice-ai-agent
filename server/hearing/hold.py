import re

from server.hearing.overlap import split_into_words

TIME = r"(?:sec|secs|second|seconds|moment|moments|minute|minutes|min|mins)"
HOLD_PHRASES = re.compile(
    rf"\b(?:hold on|hang on|bear with me|be right back|please hold|hold please"
    rf"|please wait|wait please|let me (?:think|check|see|look)"
    rf"|(?:give me|just|wait|hold on|hang on) (?:a|an|one|two|five|a few|\d+) {TIME}"
    # "One minute" alone may be the answer to "How long?".
    r"|one (?:sec|second|moment))\b"
)
POLITE_WORDS = {
    "a", "actually", "can", "could", "for", "hey", "i'll", "just", "me", "no", "oh",
    "ok", "okay", "one", "please", "second", "so", "sorry", "sure", "thank", "thanks",
    "uh", "um", "wait", "well", "will", "would", "yeah", "yes", "you",
}  # fmt: skip


def is_hold_request(text: str) -> bool:
    """As in "Hold on a second, please.", but not with a request after it."""
    words = " ".join(split_into_words(text.lower().replace("’", "'")))
    other_text, count = HOLD_PHRASES.subn(" ", words)
    return count > 0 and set(other_text.split()) <= POLITE_WORDS
