"""Tests for putting the texts of one question together."""

from server.stt import Transcript
from server.transcript import QuestionText


def guess(text):
    return Transcript(text, is_final=False)


def final(text):
    return Transcript(text, is_final=True)


def test_the_question_grows_while_the_user_talks():
    question = QuestionText()
    steps = [
        (guess("My order"), "My order"),
        (final("My order is late."), "My order is late."),
        (guess("Can you"), "My order is late. Can you"),
        (final("Can you check it?"), "My order is late. Can you check it?"),
        (final("Thanks."), "My order is late. Can you check it? Thanks."),
    ]
    for transcript, expected in steps:
        question.add(transcript)
        assert question.read() == expected


def test_a_new_guess_replaces_the_old_one():
    question = QuestionText()
    question.add(final("Hello."))
    question.add(guess("Tell me four cent"))
    question.add(guess("Tell me four sentences"))
    assert question.sure == "Hello."
    assert question.guess == "Tell me four sentences"


def test_empty_texts_during_silence_add_nothing():
    question = QuestionText()
    for transcript in [guess(""), final(""), final("Hello."), final(""), guess("")]:
        question.add(transcript)
    assert question.read() == "Hello."


def test_a_final_text_removes_a_wrong_guess():
    question = QuestionText()
    question.add(guess("Uh"))
    question.add(final(""))  # it was only a noise
    assert question.read() == ""
