"""Evaluation on held-out weeks, and week/day replay."""
from .rules import Week, DAYS_PER_WEEK

TRAIN_SEED_BASE = 1_000_000
EVAL_SEED_BASE = 9_000_000   # training never reaches this range (checked in train.py)


def play_week(policy, seed, record=False):
    w = Week(seed, record=record)
    obs = w.observe()
    while not w.done:
        obs, _, _ = w.step(policy(obs, w.legal_actions()))
    return w


def mean_daily_revenue(policy, seeds):
    total = 0
    for s in seeds:
        total += sum(play_week(policy, s).day_revenues)
    return total / (len(seeds) * DAYS_PER_WEEK)


def eval_seeds(n):
    return [EVAL_SEED_BASE + i for i in range(n)]


def change_counts(policy, seeds):
    """Days (over all seeds) on which the one change lowers the price to 2, and days with any raise."""
    to_2 = raises = 0
    for s in seeds:
        for r in play_week(policy, s, record=True).trace:
            if r["event"] == "hour" and r["changed"]:
                to_2 += r["price"] == 2 and r["price"] < r["old_price"]
                raises += r["price"] > r["old_price"]
    return {"days": len(seeds) * DAYS_PER_WEEK, "days_drop_to_2": to_2, "days_raise": raises}
