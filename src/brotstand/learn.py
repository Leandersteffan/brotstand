"""Train the published learner in several independent runs and keep the best one.

    PYTHONPATH=src .venv/Scripts/python -m brotstand.learn --out artifacts/learner_check

Three separate sets of weeks:
  training    1,000,000 and up, a separate block for every run
  validation  7,000,000 and up, used for the learning curve and to pick the run
  held-out    9,000,000 and up, not used here at all, see publish.py
"""
import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor

from .agent import save_policy
from .evaluate import EVAL_SEED_BASE, TRAIN_SEED_BASE, change_counts, mean_daily_revenue
from .learner import DayLearner
from .search import SchedulePolicy

VALIDATION_SEED_BASE = 7_000_000
RUNS = 5
WEEKS = 100_000
CHECKPOINTS = 20
CURVE_WEEKS = 200


def validation_seeds(n):
    return [VALIDATION_SEED_BASE + i for i in range(n)]


def train_seeds(run, weeks):
    first = TRAIN_SEED_BASE + run * weeks
    assert first + weeks <= VALIDATION_SEED_BASE < EVAL_SEED_BASE, "training seeds would reach validation seeds"
    return range(first, first + weeks)


def train_run(run, weeks, checkpoints=CHECKPOINTS, curve_weeks=CURVE_WEEKS):
    """One run. The curve scores the frozen policy, without practice moves."""
    learner, curve = DayLearner(seed=run), []
    block = max(1, weeks // checkpoints)
    for i, seed in enumerate(train_seeds(run, weeks), start=1):
        learner.play_and_learn(seed)
        if i % block == 0:
            curve.append({"weeks_end": i, "mean_daily_revenue":
                          mean_daily_revenue(learner.policy(), validation_seeds(curve_weeks))})
    return learner.policy(), curve


def _job(args):
    run, weeks, val_weeks = args
    policy, curve = train_run(run, weeks)
    seeds = validation_seeds(val_weeks)
    return policy, {
        "run": run, "train_seeds": [train_seeds(run, weeks)[0], train_seeds(run, weeks)[-1]],
        "validation_mean_daily_revenue": mean_daily_revenue(policy, seeds),
        "validation_change_counts": change_counts(policy, seeds), "learning_curve": curve,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=RUNS)
    ap.add_argument("--weeks", type=int, default=WEEKS)
    ap.add_argument("--validation-weeks", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=min(RUNS, max(1, (os.cpu_count() or 2) - 2)))
    ap.add_argument("--out", default="artifacts/learner_check")
    a = ap.parse_args()
    with ProcessPoolExecutor(a.workers) as pool:
        results = list(pool.map(_job, [(r, a.weeks, a.validation_weeks) for r in range(a.runs)]))
    policy, chosen = max(results, key=lambda x: x[1]["validation_mean_daily_revenue"])
    seeds = validation_seeds(a.validation_weeks)
    report = {
        "method": "Q-learning on today's revenue plus the value of a cut for tomorrow",
        "train_weeks_per_run": a.weeks, "validation_seeds": [seeds[0], seeds[-1]],
        "chosen_run": chosen["run"],
        "hand_rule_validation_mean_daily_revenue": mean_daily_revenue(SchedulePolicy(5, 7, 3), seeds),
        "runs": [r for _, r in results],
    }
    os.makedirs(a.out, exist_ok=True)
    save_policy(policy, os.path.join(a.out, "policy.json"))
    with open(os.path.join(a.out, "report.json"), "w") as f:
        json.dump(report, f, indent=1)
    for _, r in results:
        print("run", r["run"], round(r["validation_mean_daily_revenue"], 3), r["validation_change_counts"])
    print("kept run", chosen["run"], "| hand rule", round(report["hand_rule_validation_mean_daily_revenue"], 3))


if __name__ == "__main__":
    main()
