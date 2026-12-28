"""The published learner: tabular Q-learning, one table, standard library only.

What changed against the first Monte Carlo learner in agent.py:

1. A decision is scored by the money earned today, plus what a price cut is worth
   tomorrow. The first learner used the money of the whole remaining week, without
   knowing the day, so the score was mostly noise.
2. The value of a step assumes the best known next step. A random move later in the
   day no longer makes waiting look bad.
3. A practice day has at most one random move. Before it the price stays, after it the
   learner plays its own best move. Every hour gets tried this way, the last one too.
4. The step size is visits ** -0.7, so old estimates fade and later ones still settle.

No price is forbidden and no rule is built in.
"""
import random

from .agent import MIN_VISITS, WAIT_CAP, TablePolicy, features
from .rules import DAYS_PER_WEEK, HOURS, KEEP, LOAVES, PRICES, Week

STEP_POWER = 0.7
RANDOM_OPENING_DAYS = 0.25   # random opening price, then own best play
RANDOM_MOVE_DAYS = 0.65      # keep until a random hour, then any legal move, then own best play
OTHER_OPENING = 0.3          # on random-move days: chance of a random opening price
FALLBACK_OPENING = 4         # same as TablePolicy for unseen states


class DayLearner:
    def __init__(self, seed=0):
        self.rng = random.Random(seed)
        self.q = {}   # state -> {action: value}
        self.n = {}   # state -> {action: visits}
        self.opening = None
        self.move = None   # (hour, action) of today's random move, or None

    # ---- own best play
    def best(self, state, legal):
        """Best action among those tried often enough. None if there is none."""
        row = self.q.get(state)
        if not row:
            return None
        n = self.n[state]
        pool = [a for a in legal if n.get(a, 0) >= MIN_VISITS]
        return max(pool, key=row.__getitem__) if pool else None

    def value(self, state, legal):
        a = self.best(state, legal)
        if a is not None:
            return self.q[state][a]
        row = self.q.get(state)
        return max(row.values()) if row else 0.0

    # ---- practice
    def start_day(self, fell):
        rng = self.rng
        own = self.best(opening_state(fell), PRICES) or FALLBACK_OPENING
        self.opening, self.move = own, None
        u = rng.random()
        if u < RANDOM_OPENING_DAYS:
            self.opening = rng.choice(PRICES)
        elif u < RANDOM_OPENING_DAYS + RANDOM_MOVE_DAYS:
            if rng.random() < OTHER_OPENING:
                self.opening = rng.choice(PRICES)
            actions = [KEEP] + [p for p in PRICES if p != self.opening]
            self.move = (rng.randrange(HOURS), rng.choice(actions))

    def act(self, obs, legal):
        hour, price = obs[0], obs[1]
        if price == 0:
            self.start_day(obs[4])
            return self.opening
        if len(legal) == 1:
            return legal[0]
        if self.move is not None and hour <= self.move[0]:
            return self.move[1] if hour == self.move[0] else KEEP
        a = self.best(features(obs), legal)
        return KEEP if a is None else a

    # ---- learning
    def cut_bonus(self):
        """What a price cut today is worth tomorrow, as far as the learner knows."""
        after_cut, otherwise = opening_state(1), opening_state(0)
        if after_cut not in self.q or otherwise not in self.q:
            return 0.0
        return self.value(after_cut, PRICES) - self.value(otherwise, PRICES)

    def learn_day(self, steps, tomorrow=0.0):
        """steps: list of (obs, legal, action, reward) of one day, in order."""
        after = tomorrow
        for obs, legal, action, reward in reversed(steps):
            state = features(obs)
            q, n = self.q.setdefault(state, {}), self.n.setdefault(state, {})
            n[action] = n.get(action, 0) + 1
            old = q.get(action, 0.0)
            q[action] = old + n[action] ** -STEP_POWER * (reward + after - old)
            after = self.value(state, legal)

    def play_and_learn(self, seed):
        w = Week(seed)
        obs, steps = w.observe(), []
        while not w.done:
            day, legal = w.day_index, w.legal_actions()
            action = self.act(obs, legal)
            nxt, reward, _ = w.step(action)
            steps.append((obs, legal, action, reward))
            if w.day_index != day:
                last_day = day == DAYS_PER_WEEK - 1
                self.learn_day(steps, self.cut_bonus() if w.fell and not last_day else 0.0)
                steps = []
            obs = nxt

    def policy(self):
        """Frozen best play, without practice moves."""
        table = {}
        for state, row in self.q.items():
            a = self.best(state, sorted(row))
            if a is not None:
                table[state] = a
        return TablePolicy(table, WAIT_CAP)


def opening_state(fell):
    return (0, 0, LOAVES, 0, int(fell), 0)
