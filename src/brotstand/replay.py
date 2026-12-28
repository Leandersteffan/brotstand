"""Replay export for the browser: one held-out week per player, plus a scripted rise day."""
import json
from .agent import RandomPolicy
from .baselines import BASELINES
from .evaluate import play_week
from .rules import KEEP, Week, HOURS

RISE_SEED_BASE = 5_000_000   # scripted picture day; unrelated to training or held-out seeds


def drops_with_waiter_buying(trace):
    """(number of price drops, number of drops after which a waiter bought)."""
    drops = bought_after = 0
    prev_waiting = []
    for r in trace:
        if r["event"] == "open":
            prev_waiting = []
        elif r["event"] == "hour":
            if r["changed"] and r["price"] < r["old_price"]:
                drops += 1
                if set(r["bought"]) & set(prev_waiting):
                    bought_after += 1
            prev_waiting = r["waiting_now"]
    return drops, bought_after


def pick_week(learned, seeds):
    """First held-out seed where learned and noon-drop both drop and a waiter buys,
    else learned only, else noon-drop only, else the first seed."""
    noon = BASELINES["4_then_3_at_hour_4"]
    first = {"both": None, "learned": None, "noon": None}
    for s in seeds:
        l = drops_with_waiter_buying(play_week(learned, s, record=True).trace)[1] > 0
        n = drops_with_waiter_buying(play_week(noon, s, record=True).trace)[1] > 0
        key = "both" if l and n else "learned" if l else "noon" if n else None
        if key and first[key] is None:
            first[key] = s
        if first["both"] is not None:
            break
    for key in ("both", "learned", "noon"):
        if first[key] is not None:
            return first[key], key
    return seeds[0], "none"


def players(learned, untrained_seed, searched=None, first=None):
    out = {
        "untrained": RandomPolicy(untrained_seed),
        "always_3": BASELINES["always_3"],
        "drop_at_noon": BASELINES["4_then_3_at_hour_4"],
    }
    if first is not None:
        out["first_learner"] = first
    out["learned"] = learned
    if searched is not None:
        out["searched"] = searched
    return out


def build_replay(learned, report, eval_seeds, untrained_seed=0, searched=None, week_seed=None, first=None):
    if week_seed is None:
        seed, why = pick_week(learned, eval_seeds[:300])
    else:
        seed, why = week_seed, "fixed"
    out = {"report": report, "week_seed": seed, "week_choice": why, "players": {}}
    for name, pol in players(learned, untrained_seed, searched, first).items():
        w = play_week(pol, seed, record=True)
        drops, bought_after = drops_with_waiter_buying(w.trace)
        out["players"][name] = {
            "week_revenue": sum(w.day_revenues), "day_revenues": w.day_revenues,
            "price_drops": drops, "drops_followed_by_waiter_buying": bought_after,
            "trace": w.trace,
        }
    report["exported_week"] = {
        "seed": seed, "choice": why,
        "learned_drops_price": out["players"]["learned"]["price_drops"] > 0,
        "learned_price_drops": out["players"]["learned"]["price_drops"],
    }
    if searched is not None:
        report["exported_week"]["searched_price_drops"] = out["players"]["searched"]["price_drops"]
    return out


def scripted_rise_day(rise_hour=3, min_waiters=3):
    """Day 0 played by a fixed script: open at 4, keep, then rise to 5 at rise_hour.
    Blue waiting-type customers gather (price 4 > limit 3), then leave on the rise."""
    for seed in range(RISE_SEED_BASE, RISE_SEED_BASE + 2000):
        w = Week(seed, record=True)
        w.step(4)
        for h in range(HOURS):
            w.step(5 if h == rise_hour else KEEP)
            if w.day_index > 0:
                break
        t = [r for r in w.trace if r["day"] == 0]
        rise = [r for r in t if r["event"] == "hour" and r["changed"]]
        gone = [x for x in rise[0]["left"] if x["reason"] == "price_rise"]
        if len(gone) >= min_waiters:
            return {"seed": seed, "script": f"open at 4, keep, rise to 5 at hour {rise_hour}",
                    "trace": t}
    raise RuntimeError("no suitable rise day found")


def write_json(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1)
