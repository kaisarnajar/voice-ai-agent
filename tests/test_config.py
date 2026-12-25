"""Tests for the settings."""

import pytest

from server.config import load_settings


def test_defaults_are_used_when_values_are_missing_or_empty():
    settings = load_settings({"LLM_MODEL": ""})
    assert settings.llm_model == "anthropic/claude-haiku-4.5"
    assert settings.end_of_turn_threshold == 0.7


def test_our_values_replace_the_defaults():
    settings = load_settings(
        {"LLM_MODEL": "other/model", "END_OF_TURN_THRESHOLD": "0.8"}
    )
    assert settings.llm_model == "other/model"
    assert settings.end_of_turn_threshold == 0.8


def test_a_bad_number_is_explained():
    with pytest.raises(ValueError, match="END_OF_TURN_THRESHOLD must be a number"):
        load_settings({"END_OF_TURN_THRESHOLD": "high"})


@pytest.mark.parametrize(
    ("text", "expected"),
    [("true", True), ("True", True), ("false", False), ("", False)],
)
def test_fake_services_can_be_turned_on_and_off(text, expected):
    settings = load_settings({"USE_FAKE_SERVICES": text})
    assert settings.use_fake_services is expected


def test_a_bad_true_or_false_is_explained():
    with pytest.raises(ValueError, match="USE_FAKE_SERVICES must be true or false"):
        load_settings({"USE_FAKE_SERVICES": "maybe"})


def test_a_missing_key_is_named():
    settings = load_settings({"DEEPGRAM_API_KEY": "dg-test"})
    with pytest.raises(RuntimeError, match="Add OPENROUTER_API_KEY"):
        settings.require_keys()


def test_keys_are_accepted_and_never_printed():
    settings = load_settings(
        {"DEEPGRAM_API_KEY": "dg-test", "OPENROUTER_API_KEY": "or-test"}
    )
    settings.require_keys()
    printed = repr(settings)
    assert "dg-test" not in printed
    assert "or-test" not in printed
