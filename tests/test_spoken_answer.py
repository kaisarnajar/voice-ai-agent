import pytest

from server.speaking.spoken_answer import INTERRUPTED, keep_heard

SENTENCES = [
    "The moon orbits Earth.",
    "Its gravity causes the tides.",
    "It has no air.",
]
ENDS = [3.0, 5.0, 7.0]


@pytest.mark.parametrize(
    ("heard_seconds", "text"),
    [
        (0, INTERRUPTED),
        (0.1, INTERRUPTED),
        (1.5, f"The moon… {INTERRUPTED}"),
        (3.0, f"The moon orbits Earth. {INTERRUPTED}"),
        (3.1, f"The moon orbits Earth. {INTERRUPTED}"),
        (4.0, f"The moon orbits Earth. Its gravity… {INTERRUPTED}"),
        (4.99, f"The moon orbits Earth. Its gravity causes the tides. {INTERRUPTED}"),
        (7.0, "The moon orbits Earth. Its gravity causes the tides. It has no air."),
        (9.0, "The moon orbits Earth. Its gravity causes the tides. It has no air."),
    ],
)
def test_only_the_heard_part_is_kept(heard_seconds, text):
    assert keep_heard(SENTENCES, ENDS, heard_seconds) == text


def test_a_sentence_without_an_end_is_left_out():
    text = keep_heard(SENTENCES, ENDS[:1], heard_seconds=3.5)
    assert text == f"The moon orbits Earth. {INTERRUPTED}"


def test_a_sentence_without_sound_is_no_problem():
    text = keep_heard(["One.", "Two.", "Three."], [1.0, 1.0, 2.0], heard_seconds=1.0)
    assert text == f"One. Two. {INTERRUPTED}"


def test_nothing_was_said_yet():
    assert keep_heard(["One."], [], heard_seconds=0) == INTERRUPTED
    assert keep_heard([], [], heard_seconds=0) == INTERRUPTED
