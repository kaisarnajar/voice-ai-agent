import pytest

from server.hearing.echo import is_echo, remove_echo

MOON = (
    "The moon is Earth's only natural satellite, and it orbits our planet about "
    "once every twenty-seven days. Its gravity pulls on the oceans and creates "
    "the tides."
)
ORDER = (
    "Your order number four one two seven shipped on March third, and it should "
    "arrive by Friday afternoon. Is there anything else I can help you with?"
)


@pytest.mark.parametrize(
    "heard_text",
    [
        "The moon is Earth's only natural satellite",
        "the moon, is earth's only: NATURAL satellite!",
        "about once every twenty seven days",
        "creates the tides.",
        MOON,
    ],
)
def test_the_agents_own_words_are_an_echo(heard_text):
    assert is_echo(heard_text, MOON)


# Flux really heard these, when the agent's voice was quiet.
@pytest.mark.parametrize(
    ("heard_text", "agent_text"),
    [
        ("The mood is", MOON),
        ("not for satellite, and it works for planet about once every", MOON),
        ("one twenty seven. Shipped on March third, and it should", ORDER),
        ("It's on March third, and it should arrive by Friday afternoon.", ORDER),
    ],
)
def test_an_echo_with_mistakes_is_still_an_echo(heard_text, agent_text):
    assert is_echo(heard_text, agent_text)


@pytest.mark.parametrize(
    ("heard_text", "agent_text"),
    [
        ("What about Mars?", MOON),
        ("Stop.", MOON),
        ("The moon? Why?", MOON),
        ("How far is the moon from Earth?", MOON),
        ("Does the moon have gravity?", MOON),
        ("Can you change my order?", ORDER),
        ("Will it arrive by Friday?", ORDER),
        ("No, I need help with something else.", ORDER),
    ],
)
def test_the_users_words_are_not_an_echo(heard_text, agent_text):
    assert not is_echo(heard_text, agent_text)


@pytest.mark.parametrize(
    ("heard_text", "agent_text"), [("", MOON), ("...", MOON), ("Hello", ""), ("", "")]
)
def test_without_words_there_is_no_echo(heard_text, agent_text):
    assert not is_echo(heard_text, agent_text)


def test_more_words_than_the_agent_said_are_not_an_echo():
    assert not is_echo("Hello there, I have a question about Mars", "Hello there.")


@pytest.mark.parametrize(
    ("heard_text", "user_text"),
    [
        (MOON, ""),
        ("The mood is", ""),
        ("Its gravity pulls on the oceans and creates the times", ""),
        ("Its gravity pulls on the oceans. What about Mars?", "what about mars"),
        ("Its gravity pulls on the oceans. Stop.", "stop"),
        (f"{MOON} What about Mars?", "what about mars"),
        ("What about Mars?", "What about Mars?"),
        ("", ""),
    ],
)
def test_only_the_users_words_are_left(heard_text, user_text):
    assert remove_echo(heard_text, MOON) == user_text


def test_without_the_agents_voice_nothing_is_taken_out():
    assert remove_echo("What about Mars?", "") == "What about Mars?"
