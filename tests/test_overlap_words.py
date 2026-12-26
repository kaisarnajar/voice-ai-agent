import pytest

from server.overlap import find_real_words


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
