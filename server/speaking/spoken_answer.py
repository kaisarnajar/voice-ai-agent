import math
from collections.abc import Sequence
from itertools import accumulate

from server.speaking.code_blocks import is_code_block
from server.speaking.speech_text import DEFAULT_RULES, SpeechRules, make_speakable

INTERRUPTED = "[the user interrupted here]"


class SpokenAnswer:
    """The sentences of one answer, and where each one ends in the sound."""

    def __init__(self, rules: SpeechRules = DEFAULT_RULES):
        self.rules = rules
        self.sentences: list[str] = []
        self.sentence_ends: list[float] = []  # in seconds
        self.final_start = 0  # where the answer after the last tool or filler begins

    def start_final_part(self) -> None:
        self.final_start = len(self.sentences)

    def end_with(self, line: str, line_start: float, line_end: float) -> None:
        """The answer has failed. What has no sound yet will never have any."""
        last_end = self.sentence_ends[-1] if self.sentence_ends else 0.0
        if line_start > last_end:  # a sentence stopped in its middle
            self.sentence_ends.append(line_start)
        spoken_sentences = self.sentences[: len(self.sentence_ends)]
        self.sentences = [*spoken_sentences, line]
        self.sentence_ends.append(line_end)

    def get_final_sentences(self) -> list[str]:
        return self.sentences[self.final_start :]

    def is_sounding(self) -> bool:
        """Is the newest sound from the answer, and not from a filler before it?"""
        finished_sentences = len(self.sentence_ends)
        return bool(self.get_final_sentences()) and (
            finished_sentences >= self.final_start
        )

    def get_heard_text(self, heard_seconds: float) -> str:
        """Without the fillers, and what was said before a tool."""
        earlier_ends = self.sentence_ends[: self.final_start]
        start = earlier_ends[-1] if earlier_ends else 0.0
        ends = [end - start for end in self.sentence_ends[self.final_start :]]
        return keep_heard(self.get_final_sentences(), ends, heard_seconds - start)

    def get_text_between(self, start: float, end: float) -> str:
        """What the voice says in this part of the sound."""
        sentences = []
        sentence_start = 0.0
        # A sentence that is still being made has no end yet.
        sentence_ends = [*self.sentence_ends, math.inf]
        for sentence, sentence_end in zip(self.sentences, sentence_ends, strict=False):
            if sentence_start <= end and sentence_end >= start:
                sentences.append(make_speakable(sentence, self.rules))
            sentence_start = sentence_end
        return " ".join(sentences)

    def is_asking(self, heard_seconds: float) -> bool:
        """Has the voice reached the last sentence, and is it a question?"""
        if not self.sentences or len(self.sentence_ends) < len(self.sentences):
            return False
        last_sentence_start = ([0.0] + self.sentence_ends)[-2]
        is_question = make_speakable(self.sentences[-1], self.rules).endswith("?")
        return is_question and heard_seconds > last_sentence_start


def estimate_ends(sentences: Sequence[str], seconds: float) -> list[float]:
    """For a stored clip, where only the length of all the sound is known."""
    letters = list(accumulate(len(sentence) for sentence in sentences))
    return [seconds * count / letters[-1] for count in letters]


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
    if is_code_block(sentence):
        return sentence  # all of it is on the screen
    words = sentence.split()
    heard_words = words[: round(len(words) * heard_share)]
    if len(heard_words) == len(words):
        return sentence
    if not heard_words:
        return ""
    return " ".join(heard_words) + "…"
