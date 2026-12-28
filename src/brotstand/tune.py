"""Part of the first learner's history. Choose the visit penalty on training seeds 1.000.000..1.000.999 only. Never touches held-out seeds.

    PYTHONPATH=src .venv/Scripts/python -m brotstand.tune --weeks 100000 --penalty 2
"""
import argparse
from .train import train
from .evaluate import TRAIN_SEED_BASE, mean_daily_revenue, change_counts

ap = argparse.ArgumentParser()
ap.add_argument("--weeks", type=int, default=100000)
ap.add_argument("--penalty", type=float, required=True)
a = ap.parse_args()
agent, _ = train(a.weeks, penalty=a.penalty)
seeds = [TRAIN_SEED_BASE + i for i in range(1000)]
pol = agent.greedy_policy()
print("penalty", a.penalty, "train-seed revenue", mean_daily_revenue(pol, seeds), change_counts(pol, seeds))
