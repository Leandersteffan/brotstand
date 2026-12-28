"""Score the saved policies on the held-out weeks and write the files the page reads.

    PYTHONPATH=src .venv/Scripts/python -m brotstand.publish --out artifacts

Trains nothing and chooses nothing. The learner was already picked on validation weeks
(learn.py), the searched rule on training weeks (search.py).
"""
import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor

from .agent import TablePolicy, save_policy
from .baselines import BASELINES, always_5
from .evaluate import change_counts, eval_seeds, mean_daily_revenue
from .replay import build_replay, scripted_rise_day, write_json
from .search import SchedulePolicy

LEARNER = "artifacts/learner"
FIRST_POLICY = "artifacts/first_learner/policy.json"
SEARCH_POLICY = "artifacts/search_run/policy.json"
PAGE_WEEK = 9_000_000


def read(path):
    with open(path) as f:
        return json.load(f)


def load_policies():
    s = read(SEARCH_POLICY)
    return {
        "learned": TablePolicy.load(f"{LEARNER}/policy.json"),
        "searched": SchedulePolicy(s["open_price"], s["change_hour"], s["new_price"], s["min_loaves"], s["min_waiting"]),
        "first_learner": TablePolicy.load(FIRST_POLICY),
    }


def _score(args):
    name, weeks = args
    policy = {**load_policies(), **BASELINES_BY_NAME}[name]
    seeds = eval_seeds(weeks)
    return name, mean_daily_revenue(policy, seeds), change_counts(policy, seeds)


BASELINES_BY_NAME = {**BASELINES, "always_5": always_5}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-weeks", type=int, default=1000)
    ap.add_argument("--out", default="artifacts/publish_check")
    a = ap.parse_args()
    policies = load_policies()
    names = list(policies) + list(BASELINES_BY_NAME)
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        scores = list(pool.map(_score, [(n, a.eval_weeks) for n in names]))
    learner, seeds = read(f"{LEARNER}/report.json"), eval_seeds(a.eval_weeks)
    chosen = next(r for r in learner["runs"] if r["run"] == learner["chosen_run"])
    report = {
        "eval_weeks": a.eval_weeks,
        "eval_seeds": [seeds[0], seeds[-1]],
        "heldout_mean_daily_revenue": {n: r for n, r, _ in scores},
        "heldout_change_counts": {n: c for n, _, c in scores if n in policies},
        "selected_rule": policies["searched"].describe(),
        "chosen_run": learner["chosen_run"],
        "train_weeks_per_run": learner["train_weeks_per_run"],
        "validation_mean_daily_revenue_by_run": [r["validation_mean_daily_revenue"] for r in learner["runs"]],
        "learning_curve": chosen["learning_curve"],
        "other_curves": [r["learning_curve"] for r in learner["runs"] if r is not chosen],
        "learning_curve_note": (
            f"Best play without practice moves, scored on separate validation weeks. "
            f"Dark: the run that was kept. Light: the other {len(learner['runs']) - 1} runs."
        ),
        "curve_axis": "Training weeks",
    }
    os.makedirs(a.out, exist_ok=True)
    replay = build_replay(policies["learned"], report, seeds, searched=policies["searched"],
                          first=policies["first_learner"], week_seed=PAGE_WEEK)
    write_json(replay, os.path.join(a.out, "replay.json"))
    write_json(report, os.path.join(a.out, "report.json"))
    write_json(scripted_rise_day(), os.path.join(a.out, "rise_day.json"))
    save_policy(policies["learned"], os.path.join(a.out, "policy.json"))
    print(json.dumps(report["heldout_mean_daily_revenue"], indent=2))
    print(json.dumps(report["heldout_change_counts"]))


if __name__ == "__main__":
    main()
