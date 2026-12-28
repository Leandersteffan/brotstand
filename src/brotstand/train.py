"""The first Monte Carlo learner, kept to reproduce the history in the README. The current one is in learn.py.

    PYTHONPATH=src .venv/Scripts/python -m brotstand.train --weeks 30000 --penalty 2 --out artifacts/third_run

Settings are those of the first learner (wait cap 4, min visits 10, min alpha 0.01,
epsilon floor 0.05, decay over 70 percent); only the greedy choice is visit-aware.
The held-out weeks are scored once, at the end.
"""
import argparse
import json
import os
from .agent import MCAgent, TablePolicy, save_policy
from .baselines import BASELINES, always_5
from .evaluate import TRAIN_SEED_BASE, EVAL_SEED_BASE, eval_seeds, mean_daily_revenue, change_counts
from .rules import Week, DAYS_PER_WEEK
from .replay import build_replay, scripted_rise_day, write_json

FIRST_POLICY = "artifacts/first_learner/policy.json"
EPS_FLOOR = 0.05
EPS_DECAY_SHARE = 0.7


def train(weeks, seed=0, curve_blocks=20, penalty=0.0):
    assert TRAIN_SEED_BASE + weeks <= EVAL_SEED_BASE, "training seeds would reach eval seeds"
    agent = MCAgent(seed=seed, penalty=penalty)
    block = max(1, weeks // curve_blocks)
    curve, acc = [], 0
    for i in range(weeks):
        agent.epsilon = max(EPS_FLOOR, 1.0 - i / (EPS_DECAY_SHARE * weeks))
        w = Week(TRAIN_SEED_BASE + i)
        obs, total, episode = w.observe(), 0, []
        while not w.done:
            a = agent.act(obs, w.legal_actions())
            nobs, r, _ = w.step(a)
            episode.append((obs, a, r))
            obs, total = nobs, total + r
        agent.learn_episode(episode)
        acc += total
        if (i + 1) % block == 0:
            curve.append({"weeks_end": i + 1, "mean_daily_revenue": acc / (block * DAYS_PER_WEEK)})
            acc = 0
    return agent, curve


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", type=int, default=300000)
    ap.add_argument("--eval-weeks", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--penalty", type=float, default=0.0)
    ap.add_argument("--out", default="artifacts/montecarlo")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    agent, curve = train(a.weeks, a.seed, penalty=a.penalty)
    policy = agent.greedy_policy()
    first = TablePolicy.load(FIRST_POLICY)
    seeds = eval_seeds(a.eval_weeks)
    report = {
        "train_weeks": a.weeks, "eval_weeks": a.eval_weeks, "penalty": a.penalty,
        "train_seeds": [TRAIN_SEED_BASE, TRAIN_SEED_BASE + a.weeks - 1],
        "eval_seeds": [seeds[0], seeds[-1]],
        "heldout_mean_daily_revenue": {
            "learned": mean_daily_revenue(policy, seeds),
            "first_learner": mean_daily_revenue(first, seeds),
            **{n: mean_daily_revenue(p, seeds) for n, p in BASELINES.items()},
            "always_5": mean_daily_revenue(always_5, seeds),   # check only
        },
        "heldout_change_counts": {
            "new_learner": change_counts(policy, seeds),
            "first_learner": change_counts(first, seeds),
        },
        "learning_curve_note": "mean training revenue per day per block of weeks, includes exploration",
        "learning_curve": curve,
    }
    save_policy(policy, os.path.join(a.out, "policy.json"))
    replay = build_replay(policy, report, eval_seeds(min(a.eval_weeks, 300)))
    write_json(replay, os.path.join(a.out, "replay.json"))
    write_json(scripted_rise_day(), os.path.join(a.out, "rise_day.json"))
    with open(os.path.join(a.out, "report.json"), "w") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report["heldout_mean_daily_revenue"], indent=2))
    print(json.dumps(report["heldout_change_counts"]))


if __name__ == "__main__":
    main()
