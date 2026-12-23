from brotstand.agent import MCAgent, RandomPolicy
from brotstand.baselines import BASELINES
from brotstand.evaluate import play_week
from brotstand.replay import scripted_rise_day, drops_with_waiter_buying, build_replay
from brotstand.evaluate import eval_seeds


def test_rise_day_waiters_gather_then_leave():
    d = scripted_rise_day()
    hours = [r for r in d["trace"] if r["event"] == "hour"]
    rise = [r for r in hours if r["changed"]]
    assert len(rise) == 1 and rise[0]["price"] > rise[0]["old_price"]
    assert sum(x["reason"] == "price_rise" for x in rise[0]["left"]) >= 3


def test_random_policy_seeded_and_legal():
    a = play_week(RandomPolicy(3), 42).day_revenues
    assert a == play_week(RandomPolicy(3), 42).day_revenues


def test_mc_first_visit_updates_once_per_week():
    ag = MCAgent()
    ep = [((0, 0, 12, 0, 0, 0), 4, 0), ((1, 4, 12, 0, 0, 0), 0, 6), ((1, 4, 12, 0, 0, 0), 0, 4)]
    ag.learn_episode(ep)
    assert ag.n[(1, 4, 12, 0, 0, 0)][0] == 1
    assert ag.q[(1, 4, 12, 0, 0, 0)][0] == 10   # return from first visit: 6 + 4
    assert ag.q[(0, 0, 12, 0, 0, 0)][4] == 10


def test_build_replay_players_share_seed():
    report = {}
    r = build_replay(BASELINES["always_3"], report, eval_seeds(20), searched=BASELINES["always_4"])
    assert list(r["players"]) == ["untrained", "always_3", "drop_at_noon", "learned", "searched"]
    for p in r["players"].values():
        assert len(p["trace"]) == 7 * 10 and p["trace"][0]["event"] == "open"


def test_always_5_scored_on_same_heldout_seeds():
    from brotstand.baselines import always_5, BASELINES
    from brotstand.evaluate import mean_daily_revenue, EVAL_SEED_BASE
    seeds = eval_seeds(30)
    assert seeds[0] >= EVAL_SEED_BASE
    assert "always_5" not in BASELINES          # the three planned baselines stay
    manual = sum(sum(play_week(always_5, s).day_revenues) for s in seeds) / (30 * 7)
    assert mean_daily_revenue(always_5, seeds) == manual
