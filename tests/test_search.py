from brotstand.search import SchedulePolicy, candidates
from brotstand.rules import KEEP


def test_schedule_opens_then_changes_once():
    p = SchedulePolicy(5, 7, 3)
    assert p((0, 0, 12, 0, 0, 0), [2, 3, 4, 5, 6]) == 5
    assert p((6, 5, 4, 1, 0, 0), [KEEP, 2, 3, 4, 6]) == KEEP
    assert p((7, 5, 4, 1, 0, 0), [KEEP, 2, 3, 4, 6]) == 3
    assert p((7, 3, 2, 0, 0, 1), [KEEP]) == KEEP


def test_schedule_description_is_english():
    assert SchedulePolicy(5, 7, 3).describe() == "open at 5, change to 3 at hour 7"
    assert SchedulePolicy(4).describe() == "always 4, no change"
    conditional = SchedulePolicy(5, 7, 3, min_loaves=2, min_waiting=1)
    assert "at least 2 loaves" in conditional.describe()
    assert "at least 1 customer is waiting" in conditional.describe()


def test_search_keeps_price_2_legal():
    specs = {(c.open_price, c.change_hour, c.new_price) for c in candidates()}
    assert (5, 7, 2) in specs
    assert (5, 7, 3) in specs
    assert (2, None, None) in specs
