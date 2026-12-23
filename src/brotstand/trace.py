"""Step-by-step trace export for a later browser replay."""
import json
from .evaluate import play_week


def week_trace(policy, seed):
    """All days of one week: list of 'open' / 'hour' / 'close' records.

    hour records carry: day, hour, price, changed, arrivals (id,color,urgent),
    bought, waited, left (id,reason), waiting_now, loaves, revenue_so_far.
    """
    return play_week(policy, seed, record=True).trace


def day_trace(policy, seed, day=0):
    """Trace of one day of the week (earlier days are played to set the memory)."""
    return [r for r in week_trace(policy, seed) if r["day"] == day]


def write_trace(trace, path):
    with open(path, "w") as f:
        json.dump(trace, f, indent=1)
