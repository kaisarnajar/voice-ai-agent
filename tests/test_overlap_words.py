import pytest

from server.hearing.overlap import (
    Overlap,
    classify_overlap,
    find_real_words,
    is_only_stop,
)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "...",
        "Okay.",
        "OKAY!",
        "Mm-hmm. Yeah.",
        "Uh-huh",
        "Yes… right, sure.",
        "Oh—okay",
        "Oh, I see.",
        "Got it. Yeah.",
    ],
)
def test_listening_sounds_are_not_real_words(text):
    assert find_real_words(text) == []


@pytest.mark.parametrize(
    ("text", "real_words"),
    [
        ("Okay. What about Mars?", ["what", "about", "mars"]),
        ("Yeah, stop!", ["stop"]),
        ("No.", ["no"]),
        ("What's that?", ["what's", "that"]),
        ("1234", ["1234"]),
        ("It costs $3.50.", ["it", "costs", "3.50"]),
        ("I forgot it.", ["i", "forgot", "it"]),
        ("I see a problem.", ["a", "problem"]),
        ("“Mars”", ["mars"]),
        ("रुको, मुझे बताओ।", ["रुको", "मुझे", "बताओ"]),
        ("等一下", ["等一下"]),
    ],
)
def test_real_words_are_found(text, real_words):
    assert find_real_words(text) == real_words


def test_a_word_that_contains_a_listening_sound_is_real():
    assert find_real_words("Rightly so, Yesterday") == ["rightly", "so", "yesterday"]


@pytest.mark.parametrize(
    ("text", "while_speaking", "when_finished"),
    [
        ("", Overlap.IGNORE, Overlap.IGNORE),
        (" … ", Overlap.IGNORE, Overlap.IGNORE),
        ("Okay.", Overlap.LISTENING_SOUND, Overlap.LISTENING_SOUND),
        ("Oh, I see.", Overlap.LISTENING_SOUND, Overlap.LISTENING_SOUND),
        ("Stop.", Overlap.UNDECIDED, Overlap.INTERRUPT),
        ("Yeah, stop.", Overlap.UNDECIDED, Overlap.INTERRUPT),
        ("What about", Overlap.INTERRUPT, Overlap.INTERRUPT),
        ("Okay. What about Mars?", Overlap.INTERRUPT, Overlap.INTERRUPT),
    ],
)
def test_speech_over_the_agent_is_classified(text, while_speaking, when_finished):
    assert classify_overlap(text, is_final=False) == while_speaking
    assert classify_overlap(text, is_final=True) == when_finished


@pytest.mark.parametrize(
    ("text", "while_speaking", "when_finished"),
    [
        ("Yes.", Overlap.UNDECIDED, Overlap.INTERRUPT),
        ("Okay", Overlap.UNDECIDED, Overlap.INTERRUPT),
        ("Yeah, sure.", Overlap.INTERRUPT, Overlap.INTERRUPT),
        ("No.", Overlap.UNDECIDED, Overlap.INTERRUPT),
        ("Mm-hmm.", Overlap.LISTENING_SOUND, Overlap.LISTENING_SOUND),
        ("Oh, I see.", Overlap.LISTENING_SOUND, Overlap.LISTENING_SOUND),
        ("", Overlap.IGNORE, Overlap.IGNORE),
    ],
)
def test_a_yes_over_a_question_is_an_answer(text, while_speaking, when_finished):
    assert classify_overlap(text, False, is_over_question=True) == while_speaking
    assert classify_overlap(text, True, is_over_question=True) == when_finished


def test_the_decision_follows_a_growing_sentence():
    texts = ["", "Okay", "Okay what", "Okay what about", "Okay what about Mars"]
    decisions = [classify_overlap(text, is_final=False) for text in texts]
    assert decisions == [
        Overlap.IGNORE,
        Overlap.LISTENING_SOUND,
        Overlap.UNDECIDED,
        Overlap.INTERRUPT,
        Overlap.INTERRUPT,
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Stop.",
        "Wait, wait!",
        "Okay, please stop.",
        "No, stop it now.",
        "Hold on.",
        "Just a second.",
        "Okay. That’s enough.",
    ],
)
def test_only_a_stop_word_needs_no_answer(text):
    assert is_only_stop(text)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Okay.",
        "No.",
        "Stop, what about Mars?",
        "What is a bus stop?",
        "Wait for me.",
        "The waiter stopped.",
        "How long is one minute?",
    ],
)
def test_everything_else_is_not_only_a_stop_word(text):
    assert not is_only_stop(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Bye bye.", Overlap.LISTENING_SOUND),
        ("Thanks, you too.", Overlap.LISTENING_SOUND),
        ("Thank you, goodbye.", Overlap.LISTENING_SOUND),
        ("See you. Good night!", Overlap.LISTENING_SOUND),
        ("Yes, bye.", Overlap.LISTENING_SOUND),
        ("Okay.", Overlap.LISTENING_SOUND),
        ("Yes.", Overlap.INTERRUPT),
        ("Okay, bye the milk.", Overlap.INTERRUPT),
        ("Thanks, and another thing.", Overlap.INTERRUPT),
    ],
)
def test_only_closing_words_let_the_goodbye_go_on(text, expected):
    assert classify_overlap(text, True, is_over_goodbye=True) == expected


def test_a_bye_over_another_answer_interrupts_it():
    assert classify_overlap("Bye.", True) == Overlap.INTERRUPT
