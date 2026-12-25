"""Tests for the settings."""

import pytest

from server.config import load_settings

KEYS = {"DEEPGRAM_API_KEY": "dg-test", "OPENROUTER_API_KEY": "or-test"}


def test_defaults_are_used():
    settings = load_settings({"LLM_MODEL": ""})
    assert settings.llm_model == "anthropic/claude-haiku-4.5"
    assert settings.eot_threshold == 0.7


def test_environment_overrides_defaults():
    settings = load_settings({"LLM_MODEL": "other/model", "EOT_THRESHOLD": "0.8"})
    assert settings.llm_model == "other/model"
    assert settings.eot_threshold == 0.8


def test_bad_number_is_explained():
    with pytest.raises(ValueError, match="EOT_THRESHOLD must be a number"):
        load_settings({"EOT_THRESHOLD": "high"})


def test_missing_key_is_named():
    settings = load_settings({"DEEPGRAM_API_KEY": "dg-test"})
    with pytest.raises(RuntimeError, match="Missing OPENROUTER_API_KEY"):
        settings.require_keys()


def test_keys_are_accepted_and_hidden():
    settings = load_settings(KEYS)
    settings.require_keys()
    assert "dg-test" not in repr(settings)
    assert "or-test" not in repr(settings)
