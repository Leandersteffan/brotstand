import json

import pytest

from brotstand.compare import count_days, draw, first_agent_run
from brotstand.evaluate import eval_seeds
from brotstand.publish import load_policies


@pytest.fixture(scope="module")
def report():
    with open("artifacts/comparison/report.json") as f:
        return json.load(f)


def test_chart_shows_the_saved_numbers(report):
    with open("artifacts/comparison/learning.svg", encoding="utf-8") as f:
        assert f.read() == draw(report)


def test_every_day_is_counted_once(report):
    kinds = ("to_3_in_last_hour", "to_3_earlier", "to_2", "raise", "other_change", "no_change")
    for days in [*report["heldout_days"].values(), count_days(load_policies()["learned"], eval_seeds(20))]:
        assert sum(days[k] for k in kinds) == days["days"]


def test_day_counts_match_the_published_report(report):
    with open("artifacts/report.json") as f:
        published = json.load(f)["heldout_change_counts"]
    for name, days in report["heldout_days"].items():
        assert days["days"] == published[name]["days"]
        assert days["to_2"] == published[name]["days_drop_to_2"]
        assert days["raise"] == published[name]["days_raise"]


def test_first_agent_trains_on_the_same_blocks():
    result = first_agent_run(1, weeks=40, checkpoints=2, curve_weeks=2, score_weeks=2)
    assert [p["weeks_end"] for p in result["learning_curve"]] == [20, 40]
