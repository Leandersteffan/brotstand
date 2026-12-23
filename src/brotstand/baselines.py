"""The three fixed baseline rules. A policy is a callable (obs, legal) -> action."""
from .rules import KEEP


def _morning(price):
    def policy(obs, legal):
        if obs[1] == 0:
            return price
        return KEEP
    return policy


always_3 = _morning(3)
always_4 = _morning(4)
always_5 = _morning(5)   # check only, not one of the three planned baselines


def four_then_three_at_hour_4(obs, legal):
    hour, price = obs[0], obs[1]
    if price == 0:
        return 4
    if hour == 4 and not obs[5]:
        return 3
    return KEEP


BASELINES = {
    "always_3": always_3,
    "always_4": always_4,
    "4_then_3_at_hour_4": four_then_three_at_hour_4,
}
