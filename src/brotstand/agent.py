"""Tabular first-visit Monte Carlo control (epsilon-greedy, stdlib only).

The return of a step is the revenue earned from that step to the end of the
week (undiscounted). Each (observation, action) pair is updated once per week,
at its first visit, toward that return.
"""
import json
import random
from .rules import KEEP, PRICES, HOURS

WAIT_CAP = 4      # waiting-count feature cap (same as first learner)
MIN_VISITS = 10   # greedy policy ignores actions tried fewer times, if better-tried ones exist
FIRST_LEARNER_WAIT_CAP = 4   # policy files without a wait_cap field are first-learner files
PENALTY = 0.0                # visit-aware score: mean return - PENALTY / sqrt(visits)


def features(obs, wait_cap=WAIT_CAP):
    """Coarser state for learning: cap the waiting count so states are visited often."""
    hour, price, loaves, waiting, fell, used = obs
    return (hour, price, loaves, min(waiting, wait_cap), fell, used)


def pick(row, n, pool, penalty=PENALTY):
    """Best action by mean return minus penalty/sqrt(visits). Ties: the smaller price (as the first learner)."""
    return max(pool, key=lambda a: (row[a] - penalty / n[a] ** 0.5, -a))


class MCAgent:
    def __init__(self, epsilon=1.0, min_alpha=0.01, seed=0, wait_cap=WAIT_CAP, min_visits=MIN_VISITS, penalty=PENALTY):
        self.penalty = penalty
        self.wait_cap = wait_cap
        self.min_visits = min_visits
        self.q = {}   # obs -> {action: mean return}
        self.n = {}   # obs -> {action: visits}
        self.epsilon = epsilon
        self.min_alpha = min_alpha
        self.rng = random.Random(seed)
        self.plan = None

    def best(self, obs, legal):
        obs = features(obs, self.wait_cap)
        row = self.q.get(obs)
        if not row:
            return self.rng.choice(legal)
        tried = [a for a in legal if a in row]
        return pick(row, self.n[obs], tried, self.penalty) if tried else self.rng.choice(legal)

    def _new_plan(self):
        """Exploration plan for one day: open price, optional (hour, new price).

        Whole-day plans (instead of per-step noise) make late changes common
        enough to be tried: per-step noise almost always spends the one change early.
        """
        p0 = self.rng.choice(PRICES)
        if self.rng.random() < 0.8:
            return (p0, self.rng.randrange(HOURS), self.rng.choice([p for p in PRICES if p != p0]))
        return (p0, None, None)

    def act(self, obs, legal):
        if obs[1] == 0:   # morning: a new day starts
            self.plan = self._new_plan() if self.rng.random() < self.epsilon else None
        if self.plan is None:
            return self.best(obs, legal)
        p0, h, p1 = self.plan
        if obs[1] == 0:
            return p0
        return p1 if obs[0] == h and p1 in legal else KEEP

    def learn_episode(self, episode):
        """episode: list of (obs, action, reward) for one week."""
        returns, g = [0] * len(episode), 0
        for i in range(len(episode) - 1, -1, -1):
            g += episode[i][2]
            returns[i] = g
        seen = set()
        for (obs, a, _), g in zip(episode, returns):
            obs = features(obs, self.wait_cap)
            if (obs, a) in seen:
                continue
            seen.add((obs, a))
            q, n = self.q.setdefault(obs, {}), self.n.setdefault(obs, {})
            n[a] = n.get(a, 0) + 1
            alpha = max(1.0 / n[a], self.min_alpha)
            q[a] = q.get(a, 0.0) + alpha * (g - q.get(a, 0.0))

    def greedy_policy(self):
        """Frozen greedy policy; unseen states fall back to price 4 / keep."""
        table = {}
        for s, row in self.q.items():
            n = self.n[s]
            pool = [a for a in row if n[a] >= self.min_visits] or list(row)
            table[s] = pick(row, n, pool, self.penalty)
        return TablePolicy(table, self.wait_cap)


class TablePolicy:
    def __init__(self, table, wait_cap=FIRST_LEARNER_WAIT_CAP):
        self.table = table
        self.wait_cap = wait_cap
        self.unseen = 0

    def __call__(self, obs, legal):
        a = self.table.get(features(obs, self.wait_cap))
        if a is None or a not in legal:
            self.unseen += 1
            return 4 if obs[1] == 0 else KEEP
        return a

    def to_json(self):
        return {",".join(map(str, s)): a for s, a in self.table.items()}

    @classmethod
    def load(cls, path):
        with open(path) as f:
            d = json.load(f)
        return cls.from_json(d["policy"], d.get("wait_cap", FIRST_LEARNER_WAIT_CAP))

    @classmethod
    def from_json(cls, d, wait_cap=FIRST_LEARNER_WAIT_CAP):
        return cls({tuple(int(x) for x in k.split(",")): a for k, a in d.items()}, wait_cap)


class RandomPolicy:
    """Seeded random legal policy: the 'untrained' player."""

    def __init__(self, seed=0):
        self.rng = random.Random(seed)

    def __call__(self, obs, legal):
        return self.rng.choice(legal)


def save_policy(policy, path):
    with open(path, "w") as f:
        json.dump({"key": "hour,price,loaves,waiting,fell_yesterday,change_used",
                   "actions": "morning price 2..6; hour phase 0=keep else new price",
                   "wait_cap": policy.wait_cap,
                   "policy": policy.to_json()}, f)
