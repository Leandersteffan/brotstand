import pytest

from brotstand.agent import MIN_VISITS, features
from brotstand.evaluate import EVAL_SEED_BASE, mean_daily_revenue
from brotstand.baselines import always_3
from brotstand.learn import (RUNS, WEEKS, VALIDATION_SEED_BASE, train_run, train_seeds, validation_seeds)
from brotstand.learner import DayLearner, opening_state
from brotstand.rules import HOURS, KEEP, PRICES, Week

HOUR_6 = (6, 5, 4, 2, 0, 0)
HOUR_7 = (7, 5, 4, 2, 0, 0)
LEGAL = [KEEP, 2, 3, 4, 6]


def known(learner, obs, **values):
    s = features(obs)
    learner.q[s] = {int(a[1:]): v for a, v in values.items()}
    learner.n[s] = {a: MIN_VISITS for a in learner.q[s]}


def test_opening_state_matches_the_game():
    assert opening_state(0) == features(Week(1).observe())


def test_waiting_is_worth_the_best_next_move_not_the_random_one():
    ln = DayLearner()
    known(ln, HOUR_7, a0=0.0, a3=9.0)
    # a bad random move at hour 7 earns nothing, waiting at hour 6 still counts as 9
    ln.learn_day([(HOUR_6, LEGAL, KEEP, 0), (HOUR_7, LEGAL, 6, 0)])
    assert ln.q[features(HOUR_6)][KEEP] == 9.0


def test_target_is_today_plus_tomorrow_only():
    ln = DayLearner()
    ln.learn_day([(HOUR_7, LEGAL, 3, 12)], tomorrow=2.5)
    assert ln.q[features(HOUR_7)][3] == 14.5


def test_practice_day_has_one_random_move_and_every_legal_move_occurs():
    ln, seen = DayLearner(seed=1), set()
    for _ in range(6000):
        ln.start_day(0)
        if ln.move:
            hour, action = ln.move
            assert action != ln.opening
            seen.add((hour, action))
            if hour > 0:
                assert ln.act((hour - 1, ln.opening, 12, 0, 0, 0), LEGAL) == KEEP
    assert seen == {(h, a) for h in range(HOURS) for a in (KEEP,) + PRICES}   # price 2 included


def test_seed_sets_do_not_overlap():
    used = [train_seeds(r, WEEKS) for r in range(RUNS)]
    for a, b in zip(used, used[1:]):
        assert a[-1] < b[0]
    assert used[-1][-1] < VALIDATION_SEED_BASE
    assert validation_seeds(1000)[-1] < EVAL_SEED_BASE
    with pytest.raises(AssertionError):
        train_seeds(0, 6_000_001)


def test_short_training_is_repeatable_and_learns():
    policy, curve = train_run(0, 600, checkpoints=2, curve_weeks=20)
    again, _ = train_run(0, 600, checkpoints=2, curve_weeks=20)
    assert policy.table == again.table and len(curve) == 2
    seeds = validation_seeds(100)
    assert mean_daily_revenue(policy, seeds) > mean_daily_revenue(always_3, seeds)
