import re
import string
from enum import Enum, auto

LISTENING_SOUNDS = {
    "ah", "aha", "alright", "cool", "great", "hm", "hmm", "huh", "mhm", "mm", "mmm",
    "nice", "oh", "ok", "okay", "right", "sure", "uh", "um", "wow", "yeah", "yep",
    "yes", "yup",
}  # fmt: skip

LISTENING_PHRASES = r"\b(i see|got it)\b"
STOP_PHRASES = (
    r"\b(stop talking|stop it|stop|wait|hold on|hang on|pause|be quiet|quiet|shut up"
    r"|that's enough|enough|(a|one) (second|moment|minute))\b"
)
WORDS_AROUND_STOP = {"hey", "just", "no", "now", "please"}
WORD_BREAKS = r"[\s\-–—…]+"
PUNCTUATION = string.punctuation + "“”‘’¿¡।"


class Overlap(Enum):
    IGNORE = auto()
    LISTENING_SOUND = auto()
    UNDECIDED = auto()
    INTERRUPT = auto()


def classify_overlap(text: str, is_final: bool) -> Overlap:
    if not split_into_words(text):
        return Overlap.IGNORE

    real_words = find_real_words(text)
    if not real_words:
        return Overlap.LISTENING_SOUND
    if len(real_words) == 1 and not is_final:
        return Overlap.UNDECIDED  # the first word often changes a moment later
    return Overlap.INTERRUPT


def is_only_stop(text: str) -> bool:
    lower_text = text.lower().replace("’", "'")
    text_without_stop, stop_count = re.subn(STOP_PHRASES, " ", lower_text)
    other_words = set(find_real_words(text_without_stop)) - WORDS_AROUND_STOP
    return stop_count > 0 and not other_words


def find_real_words(text: str) -> list[str]:
    text_without_phrases = re.sub(LISTENING_PHRASES, "", text.lower())
    words = split_into_words(text_without_phrases)
    return [word for word in words if word not in LISTENING_SOUNDS]


def split_into_words(text: str) -> list[str]:
    words = []
    for piece in re.split(WORD_BREAKS, text):
        word = piece.strip(PUNCTUATION)
        if word:
            words.append(word)
    return words
