import json
import sys

import pytest

from benchmarks.cost import main
from server.records.cost import find_costs, load_prices

USAGE = {
    "sent_audio_seconds": 60.0,
    "input_tokens": 10_000,
    "output_tokens": 200,
    "web_searches": 1,
    "spoken_characters": 500,
    "wasted_drafts": 0,
}
# The made-up prices of the guide.
EXAMPLE_PRICES = [
    {"part": "Hearing", "usage": "sent_audio_seconds", "price": 0.010, "per": 60},
    {"part": "Claude", "usage": "input_tokens", "price": 1, "per": 1_000_000},
    {"part": "Claude", "usage": "output_tokens", "price": 4, "per": 1_000_000},
    {"part": "Voice", "usage": "spoken_characters", "price": 0.04, "per": 1000},
    {"part": "Phone", "usage": "call_seconds", "price": 0.010, "per": 60},
    {"part": "Hosting", "usage": "call_seconds", "price": 0.010, "per": 60},
]


@pytest.fixture
def report(tmp_path, monkeypatch, capsys):
    """Each argument is the text of one saved call."""

    def run(*texts):
        for number, text in enumerate(texts, start=1):
            (tmp_path / f"call_{number}.json").write_text(text)
        monkeypatch.setattr(sys, "argv", ["cost", str(tmp_path)])
        main()
        return capsys.readouterr().out

    return run


def make_call(seconds=60.0, **more):
    return json.dumps({"seconds": seconds, "usage": USAGE | more})


def find_row(report, name):
    [row] = [line for line in report.splitlines() if line.startswith(name + " ")]
    return row.removeprefix(name).split()


@pytest.mark.parametrize(
    ("input_tokens", "total"), [(9_400, "0.060"), (23_800, "0.075")]
)
def test_the_worked_example_of_the_guide(input_tokens, total):
    """Minute 1 and minute 10 of the same call."""
    usage = USAGE | {"input_tokens": input_tokens, "call_seconds": 60}
    assert f"{find_costs(usage, EXAMPLE_PRICES).total():.3f}" == total


def test_each_part_and_the_total(report):
    text = report(make_call(seconds=120.0))
    assert find_row(text, "Hearing") == ["2.00", "0.0065", "0.0032"]
    assert find_row(text, "Claude") == ["2.00", "0.0011", "0.0006"]
    assert find_row(text, "Web searches") == ["2.00", "0.0100", "0.0050"]
    assert find_row(text, "Voice") == ["2.00", "0.0150", "0.0075"]
    assert find_row(text, "Total") == ["2.00", "0.0326", "0.0163"]


def test_several_calls_are_added(report):
    text = report(make_call(), make_call(seconds=180.0, web_searches=0))
    assert find_row(text, "Total") == ["4.00", "0.0552", "0.0138"]
    assert find_row(text, "call_1") == ["1.00", "0.0326", "0.0326"]
    assert find_row(text, "call_2") == ["3.00", "0.0226", "0.0075"]


def test_files_that_we_cannot_count_are_skipped(report):
    old = json.dumps({"seconds": 60.0})
    broken = ["{", "[]", "5", make_call(input_tokens="many"), make_call(seconds=None)]
    missing_number = json.dumps({"seconds": 60.0, "usage": {}})
    text = report(
        make_call(wasted_drafts="?"),
        old,
        *broken,
        missing_number,
        make_call(seconds=0.0),
    )
    assert "Skipped files: 1 old, 6 broken" in text
    assert "1 calls of 0 seconds" in text
    assert find_row(text, "Total")[0] == "1.00"


def test_no_calls_are_explained(report):
    with pytest.raises(SystemExit, match="no calls"):
        report()


def test_every_real_price_says_where_it_comes_from():
    settings = load_prices()
    assert settings["read_on"]
    for price in settings["prices"]:
        assert price["source"].startswith("https://") or price["price"] == 0
