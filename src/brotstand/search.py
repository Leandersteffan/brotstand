"""Search one-change strategies on training weeks only, then score the winner once on held-out weeks.

The game allows one opening price and at most one later change. This search tries
those schedules, plus a few rules that drop only when bread is still left.
Price 2 stays legal. The held-out weeks are not used to choose the winner.

    PYTHONPATH=src .venv/Scripts/python -m brotstand.search --out artifacts
"""
import argparse
import json
import os
import random

from .agent import TablePolicy
from .baselines import BASELINES, always_5
from .evaluate import TRAIN_SEED_BASE, EVAL_SEED_BASE, eval_seeds, mean_daily_revenue, change_counts
from .replay import build_replay, scripted_rise_day, write_json
from .rules import KEEP, PRICES, HOURS

FIRST_POLICY = "artifacts/first_learner/policy.json"
FIRST_REPORT = "artifacts/first_learner/report.json"
PAGE_WEEK = 9_000_000

SELECT_WEEKS = 1000


class SchedulePolicy:
    """Open at one price. Optionally change once, at one hour, to one new price.

    min_loaves and min_waiting can hold the change back. Zero means no extra condition.
    """

    def __init__(self, open_price, change_hour=None, new_price=None, min_loaves=0, min_waiting=0):
        self.open_price = open_price
        self.change_hour = change_hour
        self.new_price = new_price
        self.min_loaves = min_loaves
        self.min_waiting = min_waiting

    def __call__(self, obs, legal):
        hour, price, loaves, waiting, _fell, used = obs
        if price == 0:
            return self.open_price
        if used or self.change_hour is None or hour != self.change_hour:
            return KEEP
        if loaves < self.min_loaves or waiting < self.min_waiting:
            return KEEP
        return self.new_price if self.new_price in legal else KEEP

    def spec(self):
        return {
            "open_price": self.open_price,
            "change_hour": self.change_hour,
            "new_price": self.new_price,
            "min_loaves": self.min_loaves,
            "min_waiting": self.min_waiting,
        }

    def describe(self):
        if self.change_hour is None:
            return f"always {self.open_price}, no change"
        text = (f"open at {self.open_price}, change to {self.new_price} "
                f"at hour {self.change_hour}")
        if self.min_loaves:
            text += f", only if at least {self.min_loaves} loaves remain"
        if self.min_waiting == 1:
            text += ", only if at least 1 customer is waiting"
        elif self.min_waiting:
            text += f", only if at least {self.min_waiting} customers are waiting"
        return text


def candidates():
    """Every fixed one-change schedule, then conditional drops that keep bread in view."""
    out = []
    for open_price in PRICES:
        out.append(SchedulePolicy(open_price))
        for hour in range(HOURS):
            for new_price in PRICES:
                if new_price != open_price:
                    out.append(SchedulePolicy(open_price, hour, new_price))
    for open_price in PRICES:
        for new_price in PRICES:
            if new_price >= open_price:
                continue
            for hour in range(HOURS):
                for min_loaves in (1, 2, 3, 4, 6):
                    out.append(SchedulePolicy(open_price, hour, new_price, min_loaves=min_loaves))
    return out


def select_seeds(n):
    assert TRAIN_SEED_BASE + n <= EVAL_SEED_BASE
    return [TRAIN_SEED_BASE + i for i in range(n)]


def search(select_weeks=SELECT_WEEKS, seed=0):
    seeds = select_seeds(select_weeks)
    pool = candidates()
    random.Random(seed).shuffle(pool)
    curve, best, best_score = [], None, None
    for i, policy in enumerate(pool, start=1):
        score = mean_daily_revenue(policy, seeds)
        if best_score is None or score > best_score:
            best, best_score = policy, score
        curve.append({
            "weeks_end": i,
            "mean_daily_revenue": best_score,
            "candidate_revenue": score,
        })
    return best, best_score, curve, len(pool)


def save_policy(policy, path):
    with open(path, "w") as f:
        json.dump({
            "kind": "schedule",
            "rule": policy.describe(),
            **policy.spec(),
        }, f, indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--select-weeks", type=int, default=SELECT_WEEKS)
    ap.add_argument("--eval-weeks", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="artifacts")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    policy, train_score, curve, n = search(a.select_weeks, a.seed)
    seeds = eval_seeds(a.eval_weeks)
    learned = TablePolicy.load(FIRST_POLICY) if os.path.exists(FIRST_POLICY) else None
    first_report = None
    if os.path.exists(FIRST_REPORT):
        with open(FIRST_REPORT) as f:
            first_report = json.load(f)
    heldout = {
        "searched": mean_daily_revenue(policy, seeds),
        **{name: mean_daily_revenue(p, seeds) for name, p in BASELINES.items()},
        "always_5": mean_daily_revenue(always_5, seeds),
    }
    if learned is not None:
        heldout["learned"] = mean_daily_revenue(learned, seeds)
    report = {
        "method": "schedule search on training weeks, shown beside the first Monte Carlo learner",
        "select_weeks": a.select_weeks,
        "candidates": n,
        "train_seeds": [TRAIN_SEED_BASE, TRAIN_SEED_BASE + a.select_weeks - 1],
        "eval_weeks": a.eval_weeks,
        "eval_seeds": [seeds[0], seeds[-1]],
        "selected_rule": policy.describe(),
        "selected_spec": policy.spec(),
        "train_mean_daily_revenue": train_score,
        "heldout_mean_daily_revenue": heldout,
        "heldout_change_counts": {
            "searched": change_counts(policy, seeds),
            **({"learned": change_counts(learned, seeds)} if learned is not None else {}),
        },
        "learning_curve_note": (
            "Learning curve of the first Monte Carlo learner. The values include exploration moves. "
            "Search is a separate comparison and appears in the bars, not in this curve."
        ),
        "curve_axis": "Training weeks",
        "learning_curve": first_report["learning_curve"] if first_report else curve,
        "search_curve": curve,
    }
    save_policy(policy, os.path.join(a.out, "policy.json"))
    replay_learned = learned if learned is not None else policy
    replay = build_replay(
        replay_learned, report, eval_seeds(min(a.eval_weeks, 300)),
        searched=policy if learned is not None else None,
        week_seed=PAGE_WEEK if learned is not None else None,
    )
    write_json(replay, os.path.join(a.out, "replay.json"))
    write_json(scripted_rise_day(), os.path.join(a.out, "rise_day.json"))
    with open(os.path.join(a.out, "report.json"), "w") as f:
        json.dump(report, f, indent=2)
    print(policy.describe())
    print("train", round(train_score, 3))
    print(json.dumps(report["heldout_mean_daily_revenue"], indent=2))
    print(json.dumps(report["heldout_change_counts"]))


if __name__ == "__main__":
    main()
