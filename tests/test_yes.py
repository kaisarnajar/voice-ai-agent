import pytest

from server.hearing.yes import is_clear_yes


@pytest.mark.parametrize(
    "text",
    [
        "Yes.",
        "Yeah, go ahead.",
        "Yes, please do it.",
        "Sure, thank you.",
        "Okay.",
        "Please do.",
        "Yes, save the file.",
        "Um, yes.",
    ],
)
def test_a_clear_yes(text):
    assert is_clear_yes(text)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "No.",
        "Yes, but call it tea.",
        "Yes, no, wait.",
        "Don't do it.",
        "Do not do it.",
        "Okay, stop.",
        "Okay, cancel that.",
        "Yes, in five minutes.",
        "Yes?",
        "What's the weather?",
        "Okay, what's the weather",
        "Yesterday.",
        "Thank you.",
        "Save the file.",
    ],
)
def test_everything_else_is_not_a_yes(text):
    assert not is_clear_yes(text)


def test_words_of_the_action_are_clear_only_for_that_action():
    assert is_clear_yes("Yes, cancel it.", action="cancel_order")
    assert not is_clear_yes("Okay, cancel it.", action="write_file")
    assert not is_clear_yes("Cancel it.", action="cancel_order")
