import json
import sys

import pytest

from benchmarks.analyze import find_percentile, main

MARKS = {
    "end_noticed": 200,
    "first_words": 450,
    "first_sentence": 550,
    "first_audio": 700,
}


def make_line(marks, status="done", **more):
    return json.dumps(
        {"call": "a1", "turn": 1, "status": status, "marks": marks} | more
    )


@pytest.fixture
def analyze(tmp_path, monkeypatch, capsys):
    def run(*lines):
        file = tmp_path / "some.jsonl"
        file.write_text("\n".join(lines))
        monkeypatch.setattr(sys, "argv", ["analyze", str(file)])
        main()
        return capsys.readouterr().out

    return run


def find_row(report, name):
    [row] = [line for line in report.splitlines() if line.startswith(name)]
    return row.removeprefix(name).split(maxsplit=4)


def test_percentiles_are_real_values():
    times = [3000, 600, 650, 700, 700, 750, 800, 850, 900, 1000]
    percentiles = [find_percentile(times, percent) for percent in (50, 90, 95, 99)]
    assert percentiles == [750, 1000, 3000, 3000]
    assert find_percentile(list(range(1, 101)), 95) == 95
    assert find_percentile([5], 50) == 5


def test_each_step_and_the_whole_wait(analyze):
    report = analyze(make_line(MARKS | {"browser_audio": 760, "answer_audio": 2700}))
    assert find_row(report, "Noticing the end") == ["1", "200", "200", "200"]
    assert find_row(report, "First words")[1] == "250"
    assert find_row(report, "First sentence")[1] == "100"
    assert find_row(report, "Voice")[1] == "150"
    assert find_row(report, "Browser")[1] == "60"
    assert find_row(report, "The answer")[1] == "2000"
    assert find_row(report, "Wait: first sound")[1] == "760"
    assert find_row(report, "Wait: real answer")[1] == "2700"
    assert "TOO SLOW" not in report


def test_a_slow_step_has_a_flag(analyze):
    report = analyze(make_line(MARKS | {"first_audio": 1300}))
    assert "p50 is over 200" in find_row(report, "Voice")[-1]
    wait = find_row(report, "Wait: first sound")[-1]
    assert "p50 is over 800" in wait
    assert "p95 is over 1200" in wait


def test_turns_and_skipped_lines_are_counted(analyze):
    report = analyze(
        make_line(MARKS, false_interruptions=2),
        make_line({"end_noticed": 300}, status="stopped"),
        make_line({"first_words": 9000, "first_audio": 9500}),  # a reminder
        '{"turn_id": 1, "status": "done", "marks": {}}',
        '{"call": "a1", "tur',
        "5",
        make_line({"end_noticed": "late"}),
    )
    assert "3 (2 done, 1 stopped)" in report
    assert "False interruptions: 2" in report
    assert "1 old, 3 broken" in report
    assert "Not timed:           1" in report
    assert find_row(report, "Noticing the end") == ["2", "200", "300", "300"]
    assert find_row(report, "Wait: first sound")[0] == "1"


@pytest.mark.parametrize(("count", "has_note"), [(19, True), (20, False)])
def test_a_few_turns_get_a_note(analyze, count, has_note):
    report = analyze(*[make_line(MARKS)] * count)
    assert ("fewer than 20 turns" in report) == has_note


def test_only_a_reminder_has_no_times(analyze):
    assert "Milliseconds" not in analyze(make_line({"first_audio": 500}))


def test_no_turns_and_no_file_are_explained(analyze, monkeypatch):
    with pytest.raises(SystemExit, match="There are no turns"):
        analyze("")
    monkeypatch.setattr(sys, "argv", ["analyze", "missing.jsonl"])
    with pytest.raises(SystemExit, match="We cannot read missing.jsonl"):
        main()


def test_the_drafts_are_counted(analyze):
    used = make_line(MARKS, used_draft=True, dropped_drafts=2)
    report = analyze(used, make_line(MARKS, used_draft=False, dropped_drafts=1))
    assert "Drafts:              1 used, 3 dropped" in report
    assert "0 used, 0 dropped" in analyze(make_line(MARKS))
