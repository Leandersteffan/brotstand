# Brotstand

A bakery stand with twelve loaves that spoil at closing. The seller sets a morning price and may change the sign once. A late cut can sell the last loaves, and it also changes who comes tomorrow.

Version 1 of a first reinforcement learning project by Leander Steffan. The browser page replays recorded weeks. It does not invent sales.

![The stand, the held-out scores, and the first day of the test week](docs/page.png)

## Open the page

From this folder:

```
py -3 serve.py
```

On macOS or Linux, use `python3 serve.py`. Then open http://127.0.0.1:8765/web/. If that port is taken, run `py -3 serve.py --port 8766` and open the matching address.

The page starts on **Learned**, the trained agent. **First try** is the first agent, which learned badly. **Search** is a comparison of short rules. All play the same held-out week.

## Results

| Result | Revenue per day |
|---|---|
| Search, best of 565 short rules | 47.43 |
| **Learned** | **47.41** |
| First try, the first agent | 44.47 |
| Always 5, a check | 39.93 |
| Price 4, then 3 at hour 4 | 37.89 |
| Always 3 | 36.00 |
| Always 4 | 31.94 |

Every number uses the same 1,000 held-out weeks, seeds 9,000,000 to 9,000,999. The learner was trained and picked without them.

The learned agent earns 2.93 more per day than the first one (95% interval 2.81 to 3.05). It is level with the best short rule: the gap is 0.03, with an interval that includes zero. It does not beat that rule.

## The stand

- 12 loaves a day, 8 hours. What remains is thrown away at closing.
- Morning price 2 to 6. During the day the price may change exactly once, up or down, at the start of an hour.
- Blue customers pay at most 3. Red customers pay at most 5.
- An urgent customer leaves if the price is above their limit. A waiting customer steps aside, buys if the price later falls to their limit, and leaves if the price rises.
- If only two loaves remain, waiting customers buy at the current price when it is within their limit.
- If the price fell yesterday, more customers wait and arrive later. If it stayed or rose, more are urgent and arrive earlier.
- A week has 7 days. Day 1 counts as a day on which the price stayed.

The exact rules are in `src/brotstand/rules.py`. The tests are in `tests/`.

## Why this is a learning problem

The reward is revenue. A price cut can sell the last loaves, and it also changes tomorrow's customers. Whether the cut is worth it shows up across the week.

A room tonight and a loaf today are worth nothing tomorrow. A late cut can therefore be sensible: a small sale beats a discarded loaf. Airline fares often rise toward departure, because late buyers care less about the price. This stand is the hotel and bakery case.

## What went wrong first, and the fix

The first agent used first-visit Monte Carlo for 300,000 weeks and stopped at 44.47. On 901 of 7,000 test days it dropped to 2, although Blue already buys at 3. Two more attempts with other settings scored 44.05 and 41.20. The first of these two is not a clean test, because trials were scored on the held-out weeks. The settings were not the problem. The learning signal was:

- **The score was mostly noise.** Every decision was scored by the money of the whole remaining week, but the agent could not see which day it was. For the same decision that score had a standard deviation of about 76. For the rest of the day alone it is about 6.
- **Waiting looked bad.** On practice days a random price change often followed later. "Keep the price" was blamed for it, so the agent cut too early.
- **The good move was rarely tried.** Practice used random day plans, and only 1 in 165 was "open at 5, drop to 3 in the last hour".
- **The curve was misleading.** It rose because random moves were phased out, and went flat in the week that ended.

The current learner is tabular Q-learning in `src/brotstand/learner.py`. It scores a decision by today's money plus what a cut is worth tomorrow, and assumes the best known next move. A practice day has at most one random move, at a random hour, followed by the agent's own best play. No price is forbidden and no rule is built in.

Five independent runs with 100,000 weeks each scored 47.19, 47.22, 47.18, 47.22 and 47.23 on 1,000 separate validation weeks, seeds 7,000,000 to 7,000,999. The best one was kept and then scored on the held-out weeks. The learning curve on the page shows all five, without practice moves.

## What it learned

It opens at 5 every day, so Red pays the full price. On 6,270 of 7,000 test days it drops to 3 in the last hour, so the remaining loaves go to Blue. On about 500 days it drops to 3 earlier. It never raises the price. On 58 days it still drops to 2, in situations it met too rarely to judge well.

## Search

Search compared 565 short rules on 1,000 training weeks, seeds 1,000,000 to 1,000,999, and kept the best: open at 5 and drop to 3 in the last hour. It did not invent the rule. The same rule was first found by hand, and that hand comparison was made on the held-out weeks. Search is a yardstick and not something the agent was told.

## Limits of this game

- One fixed rule is almost perfect here. On the validation weeks it earns 47.31, and a seller who knew every customer in advance would earn 48.89.
- A price cut was meant to hurt the next day. With these rules it helps: more customers wait, and they buy after the next cut. That is worth about 3.4 per day to the seller.
- Prices 2, 4 and 6 are almost never the best choice, and the rule for the last two loaves never changes anything.

A harder version needs a cut that really costs something later.

## Tests

Python 3 is enough to open the page. pytest is needed only for the tests.

Windows:

```
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
```

macOS or Linux:

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest
```

## Reproduce

The published page already contains the recorded weeks. Retraining is optional. These commands write into check folders and leave the published files alone.

Train the five runs, about 6 minutes on 5 processor cores:

```
PYTHONPATH=src .venv/Scripts/python -m brotstand.learn --out artifacts/learner_check
```

Repeat the search:

```
PYTHONPATH=src .venv/Scripts/python -m brotstand.search --out artifacts/search_check
```

Score the saved agents in `artifacts/` on the held-out weeks and rebuild the page files:

```
PYTHONPATH=src .venv/Scripts/python -m brotstand.publish --out artifacts/publish_check
```

The first agent:

```
PYTHONPATH=src .venv/Scripts/python -m brotstand.train --weeks 300000 --eval-weeks 1000 --out artifacts/montecarlo
```

On macOS or Linux, use `.venv/bin/python`. In PowerShell, set `$env:PYTHONPATH = "src"` first and leave the prefix out. The page reads `artifacts/replay.json` and `artifacts/rise_day.json`.

## Author

Leander Steffan
