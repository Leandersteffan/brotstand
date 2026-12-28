"""Compare the first agent and the current one under the same conditions, and draw the README chart.

    PYTHONPATH=src .venv/Scripts/python -m brotstand.compare --out artifacts/comparison_check

Both learners get the same training weeks. Both curves score the frozen best play, without
practice moves, on the same validation weeks. The days on the held-out weeks are only
counted for the agents that were already published. Nothing is chosen here.
"""
import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor

from .agent import MCAgent
from .evaluate import eval_seeds, mean_daily_revenue, play_week
from .learn import CHECKPOINTS, CURVE_WEEKS, RUNS, WEEKS, train_seeds, validation_seeds
from .publish import LEARNER, load_policies, read
from .rules import HOURS, Week
from .search import SchedulePolicy
from .train import EPS_DECAY_SHARE, EPS_FLOOR


def first_agent_run(run, weeks=WEEKS, checkpoints=CHECKPOINTS, curve_weeks=CURVE_WEEKS, score_weeks=1000):
    """The first learner with its own settings, on the training weeks of the current one."""
    agent, curve, block = MCAgent(seed=run), [], max(1, weeks // checkpoints)
    for i, seed in enumerate(train_seeds(run, weeks)):
        agent.epsilon = max(EPS_FLOOR, 1.0 - i / (EPS_DECAY_SHARE * weeks))
        w = Week(seed)
        obs, episode = w.observe(), []
        while not w.done:
            a = agent.act(obs, w.legal_actions())
            nobs, r, _ = w.step(a)
            episode.append((obs, a, r))
            obs = nobs
        agent.learn_episode(episode)
        if (i + 1) % block == 0:
            curve.append({"weeks_end": i + 1, "mean_daily_revenue":
                          mean_daily_revenue(agent.greedy_policy(), validation_seeds(curve_weeks))})
    return {"run": run, "learning_curve": curve, "validation_mean_daily_revenue":
            mean_daily_revenue(agent.greedy_policy(), validation_seeds(score_weeks))}


def count_days(policy, seeds):
    """What the seller does on each day: opening price, the one change, loaves thrown away."""
    c = {"days": 0, "open_at_5": 0, "to_3_in_last_hour": 0, "to_3_earlier": 0, "to_2": 0,
         "raise": 0, "other_change": 0, "no_change": 0, "loaves_thrown_away": 0}
    for s in seeds:
        for r in play_week(policy, s, record=True).trace:
            if r["event"] == "open":
                c["days"] += 1
                c["open_at_5"] += r["morning_price"] == 5
                kind = "no_change"
            elif r["event"] == "hour" and r["changed"]:
                if r["price"] > r["old_price"]:
                    kind = "raise"
                elif r["price"] == 3:
                    kind = "to_3_in_last_hour" if r["hour"] == HOURS - 1 else "to_3_earlier"
                else:
                    kind = "to_2" if r["price"] == 2 else "other_change"
            elif r["event"] == "close":
                c[kind] += 1
                c["loaves_thrown_away"] += r["discarded"]
    return c


def _days(args):
    name, weeks = args
    return name, count_days(load_policies()[name], eval_seeds(weeks))


# ---- the picture
W, H = 860, 430
LEFT, RIGHT, TOP, BOTTOM = 58, 690, 92, 366
LOW, HIGH = 30, 50
NEW, OLD, INK, SOFT, GRID, CARD = "#b8562f", "#3a68b5", "#3a3129", "#6e6253", "#e0d4bf", "#fbf7ef"


def draw(report):
    last = report["train_weeks_per_run"]
    x = lambda weeks: LEFT + (RIGHT - LEFT) * weeks / last
    y = lambda euro: BOTTOM - (BOTTOM - TOP) * (euro - LOW) / (HIGH - LOW)
    text = lambda px, py, s, size=13, fill=SOFT, extra="": (
        f'<text x="{px:.1f}" y="{py:.1f}" font-size="{size}" fill="{fill}" {extra}>{s}</text>')
    mean = lambda runs: sum(r["validation_mean_daily_revenue"] for r in runs) / len(runs)
    new, old, rule = report["current_runs"], report["first_agent_runs"], report["rule_validation"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
           f'aria-label="Revenue per day during training. Current agent about {mean(new):.1f}, '
           f'first agent about {mean(old):.1f}." font-family="Segoe UI, Helvetica, Arial, sans-serif">',
           f'<rect width="{W}" height="{H}" rx="12" fill="{CARD}"/>',
           text(24, 34, "Same training weeks, better learner", 19, INK, 'font-weight="600"'),
           text(24, 56, f"Revenue per day in €, best play without practice moves, {len(new)} runs each")]
    for euro in range(LOW, HIGH + 1, 5):
        out.append(f'<line x1="{LEFT}" x2="{RIGHT}" y1="{y(euro):.1f}" y2="{y(euro):.1f}" stroke="{GRID}"/>')
        out.append(text(LEFT - 10, y(euro) + 4, euro, 12, SOFT, 'text-anchor="end"'))
    for part in range(5):
        weeks = last * part // 4
        out.append(text(x(weeks), BOTTOM + 21, f"{weeks:,}", 12, SOFT, 'text-anchor="middle"'))
    out.append(text((LEFT + RIGHT) / 2, BOTTOM + 44, "Training weeks", 12, SOFT, 'text-anchor="middle"'))
    out.append(f'<line x1="{LEFT}" x2="{RIGHT}" y1="{y(rule):.1f}" y2="{y(rule):.1f}" '
               f'stroke="{INK}" stroke-width="1.2" stroke-dasharray="5 4"/>')
    for runs, color in ((old, OLD), (new, NEW)):
        for r in runs:
            points = " ".join(f'{x(p["weeks_end"]):.1f},{y(p["mean_daily_revenue"]):.1f}' for p in r["learning_curve"])
            out.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2" '
                       f'stroke-linejoin="round" stroke-opacity="0.8"/>')
    out.append(text(RIGHT + 12, y(rule) - 9, f"Best short rule {rule:.1f}", 13, INK))
    for runs, color, name, at in ((new, NEW, "Current agent", y(rule) + 13), (old, OLD, "First agent", y(mean(old)) + 4)):
        out.append(f'<rect x="{RIGHT + 12}" y="{at - 6:.1f}" width="14" height="3" rx="1.5" fill="{color}"/>')
        out.append(text(RIGHT + 32, at, f"{name} {mean(runs):.1f}", 13, INK, 'font-weight="600"'))
    return "\n".join(out + ["</svg>"]) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=RUNS)
    ap.add_argument("--eval-weeks", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=min(RUNS, max(1, (os.cpu_count() or 2) - 2)))
    ap.add_argument("--out", default="artifacts/comparison_check")
    a = ap.parse_args()
    learner = read(f"{LEARNER}/report.json")
    names = ["first_learner", "learned", "searched"]
    with ProcessPoolExecutor(a.workers) as pool:
        first = pool.map(first_agent_run, range(a.runs))
        days = dict(pool.map(_days, [(n, a.eval_weeks) for n in names]))
        first = list(first)
    report = {
        "train_weeks_per_run": learner["train_weeks_per_run"],
        "rule_validation": mean_daily_revenue(SchedulePolicy(5, 7, 3), validation_seeds(1000)),
        "first_agent_runs": first,
        "current_runs": [{k: r[k] for k in ("run", "learning_curve", "validation_mean_daily_revenue")}
                         for r in learner["runs"]],
        "heldout_days": days,
    }
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "report.json"), "w") as f:
        json.dump(report, f, indent=1)
    with open(os.path.join(a.out, "learning.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write(draw(report))
    print("first agent", [round(r["validation_mean_daily_revenue"], 2) for r in first])
    print(json.dumps(days, indent=1))


if __name__ == "__main__":
    main()
