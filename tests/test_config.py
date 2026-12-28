import pytest

from server.config import load_settings


def test_defaults_are_used_when_values_are_missing_or_empty():
    settings = load_settings({"LLM_MODEL": ""})
    assert settings.llm_model == "claude-haiku-5-5"
    assert settings.end_of_turn_threshold == 0.7
    assert settings.eager_end_of_turn_threshold == 0.4


def test_our_values_replace_the_defaults():
    settings = load_settings(
        {
            "LLM_MODEL": "other/model",
            "END_OF_TURN_THRESHOLD": "0.8",
            "EAGER_END_OF_TURN_THRESHOLD": "0.5",
        }
    )
    assert settings.llm_model == "other/model"
    assert settings.end_of_turn_threshold == 0.8
    assert settings.eager_end_of_turn_threshold == 0.5


@pytest.mark.parametrize(
    ("text", "key_terms"),
    [
        (None, []),
        ("", []),
        ("Silero", ["Silero"]),
        (" Silero ,, Claude Haiku, ", ["Silero", "Claude Haiku"]),
    ],
)
def test_the_key_terms_are_read(text, key_terms):
    env = {} if text is None else {"KEY_TERMS": text}
    assert load_settings(env).key_terms == key_terms


def test_the_local_tools_are_off_until_we_turn_them_on():
    assert not load_settings({}).has_local_tools
    assert not load_settings({"LOCAL_TOOLS": "off"}).has_local_tools
    assert load_settings({"LOCAL_TOOLS": "on"}).has_local_tools


def test_the_early_drafts_can_be_turned_off():
    settings = load_settings({"EAGER_END_OF_TURN_THRESHOLD": "off"})
    assert settings.eager_end_of_turn_threshold is None


def test_a_bad_number_is_explained():
    with pytest.raises(ValueError, match="END_OF_TURN_THRESHOLD must be a number"):
        load_settings({"END_OF_TURN_THRESHOLD": "high"})


def test_the_order_of_a_date_is_checked():
    assert load_settings({}).date_order == "dmy"
    assert load_settings({"DATE_ORDER": "mdy"}).date_order == "mdy"
    with pytest.raises(ValueError, match="DATE_ORDER must be dmy or mdy"):
        load_settings({"DATE_ORDER": "ymd"})


def test_a_missing_key_is_named():
    settings = load_settings({"DEEPGRAM_API_KEY": "dg-test"})
    with pytest.raises(RuntimeError, match="Add ANTHROPIC_API_KEY"):
        settings.require_keys()


def test_keys_are_accepted_and_never_printed():
    settings = load_settings(
        {"DEEPGRAM_API_KEY": "dg-test", "ANTHROPIC_API_KEY": "an-test"}
    )
    settings.require_keys()
    printed = repr(settings)
    assert "dg-test" not in printed
    assert "an-test" not in printed


def test_the_limits_have_defaults_and_can_be_changed():
    settings = load_settings({})
    assert (settings.max_calls, settings.max_dollars_per_day) == (3, 3)
    settings = load_settings({"MAX_CALLS": "1", "MAX_DOLLARS_PER_DAY": "0.5"})
    assert (settings.max_calls, settings.max_dollars_per_day) == (1, 0.5)


@pytest.mark.parametrize("name", ["MAX_CALLS", "MAX_DOLLARS_PER_DAY"])
@pytest.mark.parametrize("text", ["0", "-1", "nan", "inf", "many"])
def test_a_wrong_limit_is_explained(name, text):
    with pytest.raises(ValueError, match=f"{name} must be"):
        load_settings({name: text})
