import re
import string

LISTENING_SOUNDS = {
    "ah", "aha", "alright", "cool", "great", "hm", "hmm", "huh", "mhm", "mm", "mmm",
    "nice", "oh", "ok", "okay", "right", "sure", "uh", "um", "wow", "yeah", "yep",
    "yes", "yup",
}  # fmt: skip

LISTENING_PHRASES = r"\b(i see|got it)\b"
WORD_BREAKS = r"[\s\-–—…]+"
PUNCTUATION = string.punctuation + "“”‘’¿¡।"


def find_real_words(text: str) -> list[str]:
    text = re.sub(LISTENING_PHRASES, "", text.lower())
    real_words = []
    for piece in re.split(WORD_BREAKS, text):
        word = piece.strip(PUNCTUATION)
        if word and word not in LISTENING_SOUNDS:
            real_words.append(word)
    return real_words
