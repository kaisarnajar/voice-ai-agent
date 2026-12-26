from collections.abc import Sequence

INTERRUPTED = "[the user interrupted here]"


def keep_heard(
    sentences: Sequence[str], sentence_ends: Sequence[float], heard_seconds: float
) -> str:
    heard_sentences = []
    start = 0.0
    # A sentence without an end was still being made, so it is left out.
    for sentence, end in zip(sentences, sentence_ends, strict=False):
        if heard_seconds >= end:
            heard_sentences.append(sentence)
        elif heard_seconds > start:
            heard_share = (heard_seconds - start) / (end - start)
            heard_sentences.append(cut_sentence(sentence, heard_share))
        start = end

    heard_text = " ".join(heard_sentences).strip()
    if sentences and heard_text == " ".join(sentences):
        return heard_text
    return f"{heard_text} {INTERRUPTED}".strip()


def cut_sentence(sentence: str, heard_share: float) -> str:
    words = sentence.split()
    heard_words = words[: round(len(words) * heard_share)]
    if len(heard_words) == len(words):
        return sentence
    if not heard_words:
        return ""
    return " ".join(heard_words) + "…"
