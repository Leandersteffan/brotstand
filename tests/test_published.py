import json

from brotstand.evaluate import EVAL_SEED_BASE, play_week
from brotstand.publish import load_policies


def test_page_replays_exactly_what_the_saved_agents_do():
    with open("artifacts/replay.json") as f:
        replay = json.load(f)
    assert replay["week_seed"] == EVAL_SEED_BASE
    for name, policy in load_policies().items():
        assert replay["players"][name]["trace"] == play_week(policy, replay["week_seed"], record=True).trace


def test_published_files_agree():
    with open("artifacts/report.json") as f:
        report = json.load(f)
    with open("artifacts/replay.json") as f:
        assert json.load(f)["report"]["heldout_mean_daily_revenue"] == report["heldout_mean_daily_revenue"]
    with open("artifacts/policy.json") as a, open("artifacts/learner/policy.json") as b:
        assert json.load(a) == json.load(b)
