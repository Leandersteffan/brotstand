"""Game rules for the bread stand. See BRIEF.md.

A Week is 7 Days. A Day has 12 loaves, 8 hours (0..7), one allowed price change.
Memory (did yesterday's change lower the price?) shapes today's arrivals.
"""
import random
from dataclasses import dataclass

LOAVES = 12
HOURS = 8
DAYS_PER_WEEK = 7
PRICES = (2, 3, 4, 5, 6)
LIMITS = {"blue": 3, "red": 5}
KEEP = 0  # hour-phase action meaning "do not change"

# Arrival model. Memory changes counts visibly: share of waiting customers and
# the hour distribution both shift.
WAITING_SHARE_FELL = 0.7
WAITING_SHARE_OTHER = 0.2
HOUR_WEIGHTS_FELL = (1, 1, 1, 1, 2, 3, 3, 3)    # later in the day
HOUR_WEIGHTS_OTHER = (3, 3, 3, 2, 1, 1, 1, 1)   # toward the morning


@dataclass(frozen=True)
class Customer:
    id: int
    color: str      # "blue" or "red"
    urgent: bool    # False means waiting-type
    hour: int       # arrival hour

    @property
    def limit(self):
        return LIMITS[self.color]


def day_seed(week_seed, day):
    return f"{week_seed}/{day}"


def make_arrivals(week_seed, day, fell_yesterday):
    """Arrivals for one day, list of lists indexed by hour.

    Count and colors depend only on (seed, day). Memory only reassigns who is
    waiting and when people arrive, using the same underlying random draws.
    """
    rng = random.Random(day_seed(week_seed, day))
    n = rng.randint(12, 20)
    colors = ["blue" if rng.random() < 0.5 else "red" for _ in range(n)]
    wait_u = [rng.random() for _ in range(n)]
    hour_u = [rng.random() for _ in range(n)]
    share = WAITING_SHARE_FELL if fell_yesterday else WAITING_SHARE_OTHER
    k_wait = round(share * n)
    waiting = set(sorted(range(n), key=wait_u.__getitem__)[:k_wait])
    weights = HOUR_WEIGHTS_FELL if fell_yesterday else HOUR_WEIGHTS_OTHER
    total = float(sum(weights))
    hours = []
    for u in hour_u:
        acc, h = 0.0, HOURS - 1
        for i, w in enumerate(weights):
            acc += w / total
            if u < acc:
                h = i
                break
        hours.append(h)
    order = sorted(range(n), key=lambda i: (hours[i], i))  # arrival order
    by_hour = [[] for _ in range(HOURS)]
    for new_id, i in enumerate(order):
        by_hour[hours[i]].append(Customer(new_id, colors[i], i not in waiting, hours[i]))
    return by_hour


class Day:
    def __init__(self, arrivals, fell_yesterday=False, day_index=0):
        self.arrivals = arrivals
        self.fell_yesterday = fell_yesterday
        self.day_index = day_index
        self.hour = 0
        self.price = None           # morning price not yet set
        self.morning_price = None
        self.loaves = LOAVES
        self.waiting = []           # Customers, in the order they started waiting
        self.change_used = False
        self.fell_today = False     # the one change lowered the price
        self.revenue = 0
        self.closed = False

    def set_morning_price(self, price):
        if self.price is not None:
            raise ValueError("morning price already set")
        _check_price(price)
        self.price = self.morning_price = price

    def _buy(self, c, bought):
        self.loaves -= 1
        self.revenue += self.price
        bought.append(c.id)

    def _serve_waiters(self, bought):
        """Waiters buy, in waiting order, if price is within limit and bread remains."""
        still = []
        for c in self.waiting:
            if self.loaves > 0 and self.price <= c.limit:
                self._buy(c, bought)
            else:
                still.append(c)
        self.waiting = still

    def play_hour(self, new_price=None):
        """Run the current hour: optional change, waiters, arrivals. Returns a trace record."""
        if self.price is None or self.closed or self.hour >= HOURS:
            raise ValueError("day not in an hour phase")
        h = self.hour
        bought, waited, left = [], [], []
        old = self.price
        changed = False
        if new_price is not None:
            if self.change_used:
                raise ValueError("the one change was already used")
            _check_price(new_price)
            if new_price == old:
                raise ValueError("new price must differ from current price")
            self.price, self.change_used, changed = new_price, True, True
            if new_price > old:
                left += [(c.id, "price_rise") for c in self.waiting]
                self.waiting = []
            else:
                self.fell_today = True
                self._serve_waiters(bought)
        if self.loaves <= 2:                      # two-loaf rule, start of hour
            self._serve_waiters(bought)
        arrived = self.arrivals[h]
        for c in arrived:
            if self.price <= c.limit:
                if self.loaves > 0:
                    self._buy(c, bought)
                else:
                    left.append((c.id, "sold_out"))
            elif c.urgent:
                left.append((c.id, "urgent"))
            else:
                self.waiting.append(c)
                waited.append(c.id)
        if self.loaves <= 2:                      # two-loaf rule, after sales
            self._serve_waiters(bought)
        self.hour += 1
        return {
            "event": "hour", "day": self.day_index, "hour": h, "price": self.price,
            "changed": changed, "old_price": old if changed else None,
            "arrivals": [{"id": c.id, "color": c.color, "urgent": c.urgent} for c in arrived],
            "bought": bought, "waited": waited,
            "left": [{"id": i, "reason": r} for i, r in left],
            "waiting_now": [c.id for c in self.waiting],
            "loaves": self.loaves, "revenue_so_far": self.revenue,
        }

    def close(self):
        """Closing: every waiting customer leaves, unsold bread is discarded."""
        left = [{"id": c.id, "reason": "closing"} for c in self.waiting]
        self.waiting = []
        discarded, self.closed = self.loaves, True
        self.loaves = 0
        return {"event": "close", "day": self.day_index, "left": left,
                "discarded": discarded, "revenue": self.revenue}


def _check_price(p):
    if p not in PRICES:
        raise ValueError(f"price must be in 2..6, got {p!r}")


class Week:
    """Seven days. Memory carries inside the week only.

    Observation: (hour, price, loaves, n_waiting, fell_yesterday, change_used)
    with price 0 meaning the morning price is not set yet.
    Actions: morning phase -> price 2..6; hour phase -> KEEP (0) or a different price 2..6.
    Reward: revenue earned by the step (sums to the day's revenue).
    """

    def __init__(self, seed, record=False):
        self.seed = seed
        self.record = record
        self.trace = []
        self.day_index = 0
        self.fell = False  # first day: treated as "price stayed"
        self.day_revenues = []
        self.done = False
        self._new_day()

    def _new_day(self):
        arr = make_arrivals(self.seed, self.day_index, self.fell)
        self.day = Day(arr, self.fell, self.day_index)

    def observe(self):
        d = self.day
        return (d.hour, d.price or 0, d.loaves, len(d.waiting), int(d.fell_yesterday), int(d.change_used))

    def legal_actions(self):
        d = self.day
        if d.price is None:
            return list(PRICES)
        if d.change_used:
            return [KEEP]
        return [KEEP] + [p for p in PRICES if p != d.price]

    def step(self, action):
        if self.done:
            raise ValueError("week is over")
        d = self.day
        reward = 0
        if d.price is None:
            d.set_morning_price(action)
            if self.record:
                self.trace.append({"event": "open", "day": d.day_index, "morning_price": action,
                                   "fell_yesterday": d.fell_yesterday, "loaves": LOAVES})
        else:
            before = d.revenue
            rec = d.play_hour(None if action == KEEP else action)
            reward = d.revenue - before
            if self.record:
                self.trace.append(rec)
            if d.hour == HOURS:
                crec = d.close()
                if self.record:
                    self.trace.append(crec)
                self.day_revenues.append(d.revenue)
                self.fell = d.fell_today
                self.day_index += 1
                if self.day_index == DAYS_PER_WEEK:
                    self.done = True
                else:
                    self._new_day()
        return self.observe(), reward, self.done
