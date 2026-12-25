"""Tests for cutting the answer into sentences."""

import pytest

from server.sentences import SentenceSplitter


def split(*pieces):
    """Send all pieces through the splitter and collect every sentence."""
    splitter = SentenceSplitter()
    sentences = []
    for piece in pieces:
        sentences += splitter.add(piece)
    rest = splitter.finish()
    if rest:
        sentences.append(rest)
    return sentences


def test_a_sentence_comes_out_as_soon_as_it_is_complete():
    splitter = SentenceSplitter()
    assert splitter.add("The capital of France is Pa") == []
    assert splitter.add("ris.") == []  # more may follow, as in "3." and "14"
    assert splitter.add(" It is") == ["The capital of France is Paris."]
    assert splitter.add(" big.") == []
    assert splitter.finish() == "It is big."


@pytest.mark.parametrize(
    ("text", "sentences"),
    [
        ("Pi is 3.14 today.", ["Pi is 3.14 today."]),
        ("Hi! How are you? Good.", ["Hi!", "How are you?", "Good."]),
        ("Really?! Wait... Yes.", ["Really?!", "Wait...", "Yes."]),
        ('He said "Yes." Then he left.', ['He said "Yes."', "Then he left."]),
        ("(It is old.) Very old.", ["(It is old.)", "Very old."]),
        ("One.\nTwo.", ["One.", "Two."]),
        ("No mark at the end", ["No mark at the end"]),
        ("One. ", ["One."]),
        ("", []),
    ],
)
def test_the_size_of_the_pieces_does_not_matter(text, sentences):
    assert split(text) == sentences
    assert split(*text) == sentences  # one letter at a time


def test_it_can_be_used_again_after_finish():
    splitter = SentenceSplitter()
    splitter.add("First answer")
    splitter.finish()
    assert splitter.add("Second answer. ") == ["Second answer."]
