import pytest
from brotstand.rules import (Customer, Day, Week, make_arrivals, HOURS, KEEP, LOAVES)
from brotstand.baselines import BASELINES
from brotstand.evaluate import play_week, TRAIN_SEED_BASE, EVAL_SEED_BASE


def C(i, color, urgent, hour=0):
    return Customer(i, color, urgent, hour)


def day_with(by_hour, price):
    arr = [[] for _ in range(HOURS)]
    for h, cs in by_hour.items():
        arr[h] = cs
    d = Day(arr)
    d.set_morning_price(price)
    return d


def test_start_state():
    d = day_with({}, 3)
    assert d.loaves == 12 and d.revenue == 0 and not d.change_used


def test_blue_refuses_4_urgent_leaves():
    d = day_with({0: [C(0, "blue", True)]}, 4)
    r = d.play_hour()
    assert r["bought"] == [] and r["left"] == [{"id": 0, "reason": "urgent"}] and d.loaves == 12


def test_blue_buys_at_3_red_buys_at_4_and_5():
    d = day_with({0: [C(0, "blue", True), C(1, "red", True)]}, 3)
    assert d.play_hour()["bought"] == [0, 1] and d.revenue == 6
    d = day_with({0: [C(0, "red", True)]}, 5)
    assert d.play_hour()["bought"] == [0] and d.revenue == 5
    d = day_with({0: [C(0, "red", False)]}, 6)
    assert d.play_hour()["waited"] == [0]


def test_waiting_customer_waits():
    d = day_with({0: [C(0, "blue", False)]}, 4)
    r = d.play_hour()
    assert r["waited"] == [0] and r["bought"] == [] and r["waiting_now"] == [0]


def test_drop_lets_waiter_buy_in_waiting_order_before_arrivals():
    d = day_with({0: [C(0, "blue", False), C(1, "red", False)], 1: [C(2, "blue", True)]}, 6)
    d.play_hour()
    r = d.play_hour(3)  # drop at start of hour 1
    assert r["changed"] and r["bought"] == [0, 1, 2]  # waiters first, then new arrival
    assert d.revenue == 9 and d.waiting == []


def test_drop_not_enough_for_blue_stays_waiting():
    d = day_with({0: [C(0, "blue", False)]}, 6)
    d.play_hour()
    r = d.play_hour(4)
    assert r["bought"] == [] and r["waiting_now"] == [0]


def test_drop_no_bread_waiter_cannot_buy():
    d = day_with({0: [C(0, "red", False)]}, 6)
    d.play_hour()
    d.loaves = 0
    assert d.play_hour(4)["bought"] == []


def test_rise_sends_waiters_away():
    d = day_with({0: [C(0, "blue", False)]}, 4)
    d.play_hour()
    r = d.play_hour(5)
    assert r["left"] == [{"id": 0, "reason": "price_rise"}] and d.waiting == []


def test_two_loaf_rule_start_of_hour():
    d = day_with({}, 3)
    d.waiting = [C(0, "red", False)]
    d.loaves = 2
    r = d.play_hour()      # no change, but <=2 loaves: waiter within limit buys
    assert r["bought"] == [0] and d.loaves == 1


def test_two_loaf_rule_not_applied_above_two_or_above_limit():
    d = day_with({}, 4)
    d.waiting = [C(0, "red", False), C(1, "blue", False)]
    d.loaves = 3
    assert d.play_hour()["bought"] == []
    d.loaves = 2
    assert d.play_hour()["bought"] == [0]  # blue's limit 3 < 4


def test_two_loaf_rule_after_sales():
    d = day_with({0: [C(0, "red", True)]}, 4)
    d.waiting = [C(1, "red", False)]
    d.loaves = 3
    r = d.play_hour()  # arrival buys -> 2 left -> waiter buys
    assert r["bought"] == [0, 1] and d.loaves == 1


def test_sold_out_leaves():
    d = day_with({0: [C(0, "red", True)]}, 3)
    d.loaves = 0
    assert d.play_hour()["left"] == [{"id": 0, "reason": "sold_out"}]


def test_closing():
    d = day_with({0: [C(0, "blue", False)]}, 4)
    for _ in range(HOURS):
        d.play_hour()
    r = d.close()
    assert r["left"] == [{"id": 0, "reason": "closing"}] and r["discarded"] == 12
    assert d.waiting == [] and d.loaves == 0


def test_single_change():
    d = day_with({}, 4)
    d.play_hour(3)
    with pytest.raises(ValueError):
        d.play_hour(5)
    d = day_with({}, 4)
    with pytest.raises(ValueError):
        d.play_hour(4)            # must differ
    with pytest.raises(ValueError):
        d.play_hour(7)            # out of range
    d = day_with({}, 4)
    d.play_hour()                 # keep does not use the change
    d.play_hour(5)


def test_legal_actions_after_change():
    w = Week(1)
    w.step(4)
    assert w.legal_actions() == [KEEP, 2, 3, 5, 6]
    w.step(3)
    assert w.legal_actions() == [KEEP]


def mean_stats(fell):
    n_wait = n_tot = 0
    hours = []
    for s in range(200):
        for by_hour in [make_arrivals(s, 0, fell)]:
            for h, cs in enumerate(by_hour):
                for c in cs:
                    n_tot += 1
                    n_wait += not c.urgent
                    hours.append(h)
    return n_wait / n_tot, sum(hours) / len(hours)


def test_memory_changes_mix():
    wf, hf = mean_stats(True)
    wo, ho = mean_stats(False)
    assert wf > wo + 0.3
    assert hf > ho + 1.0


def test_arrival_counts_modest_and_same_between_memory():
    for s in range(50):
        a = sum(len(x) for x in make_arrivals(s, 2, True))
        b = sum(len(x) for x in make_arrivals(s, 2, False))
        assert a == b and 12 <= a <= 20


def test_memory_flows_through_week_and_first_day_is_stayed():
    w = Week(5)
    assert w.observe()[4] == 0
    w.step(6)
    w.step(KEEP)             # hour 0
    w.step(3)                # drop at hour 1
    for _ in range(HOURS - 2):
        w.step(KEEP)
    assert w.day_index == 1 and w.observe()[4] == 1
    w.step(3)
    for _ in range(HOURS):
        w.step(KEEP)         # no change today -> tomorrow not "fell"
    assert w.observe()[4] == 0


def test_rise_does_not_count_as_fell():
    w = Week(5)
    w.step(3)
    w.step(5)
    for _ in range(HOURS - 1):
        w.step(KEEP)
    assert w.observe()[4] == 0


def test_seed_repeatable():
    assert make_arrivals(7, 3, False) == make_arrivals(7, 3, False)
    assert make_arrivals(7, 3, False) != make_arrivals(8, 3, False)
    p = BASELINES["always_4"]
    assert play_week(p, 11).day_revenues == play_week(p, 11).day_revenues


def test_week_has_seven_days_and_revenue_is_reward_sum():
    w = Week(3)
    obs, total = w.observe(), 0
    p = BASELINES["4_then_3_at_hour_4"]
    while not w.done:
        obs, r, _ = w.step(p(obs, w.legal_actions()))
        total += r
    assert len(w.day_revenues) == 7 and total == sum(w.day_revenues)


def test_trace_fields():
    t = play_week(BASELINES["4_then_3_at_hour_4"], 3, record=True).trace
    hour = [r for r in t if r["event"] == "hour"]
    assert len(hour) == 56 and sum(r["changed"] for r in hour) == 7
    for k in ("hour", "price", "loaves", "arrivals", "bought", "waited", "left", "revenue_so_far", "changed"):
        assert k in hour[0]


def test_train_and_eval_seeds_disjoint():
    assert TRAIN_SEED_BASE + 500_000 < EVAL_SEED_BASE
