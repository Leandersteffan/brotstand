# Brotstand

A bakery stand with twelve loaves that spoil at closing. The seller sets a morning price and may change the sign once. A late cut can sell the last loaves, and it also changes who comes tomorrow.

Version 1 of my first reinforcement learning project. The first agent lost clearly to a one-line rule. I found out why, fixed how it learns, and now it plays level with the best short rule: **44.47 before, 47.41 now**. The story is in [From the first agent to this one](#from-the-first-agent-to-this-one).

**[Watch it sell bread in your browser](https://leandersteffan.github.io/brotstand/)**. Nothing to install. The page replays recorded weeks. It does not invent sales.

[![The stand, the held-out scores, and the first day of the test week](docs/page.png)](https://leandersteffan.github.io/brotstand/)

## Open the page

Online: https://leandersteffan.github.io/brotstand/

Or on your own computer, from this folder:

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

Every number uses the same 1,000 held-out weeks, seeds 9,000,000 to 9,000,999. The current agent was trained and picked without them. The best of its five runs was chosen on separate validation weeks, seeds 7,000,000 to 7,000,999.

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

## From the first agent to this one

The first agent looked finished and was not. It earned 44.47 a day, while a one-line rule earned 47.43. I went back, found out why, and rebuilt how it learns. The game rules stayed the same.

| On the same 7,000 held-out days | First agent | Current agent |
|---|---|---|
| Revenue per day | 44.47 | **47.41** |
| Gap to the best short rule | 2.96 | **0.03** |
| Days with a drop to 3 in the last hour | 2,640 | **6,270** |
| Days with a drop to 2, although Blue already buys at 3 | 901 | **58** |
| Days with a price rise | 208 | **0** |
| Loaves thrown away per day | 1.14 | **0.56** |
| Training weeks | 300,000 | 100,000 per run, best of 5 runs |

Both agents open at 5 every day. The whole difference is what they do with the one price change.

### Why the first one was worse

It used first-visit Monte Carlo. Two more attempts with other settings scored 44.05 and 41.20, so changing the settings did not help. The way it learned was the problem:

1. **The score was mostly noise.** Every decision was scored by the money of the whole remaining week, but the agent could not see which day it was. For the same decision that score had a standard deviation of about 76. For the rest of the day alone it is about 6.
2. **Waiting looked bad.** On practice days a random price change often followed later. "Keep the price" got the blame, so the agent cut too early.
3. **The good move was rarely tried.** Practice used random day plans, and only 1 in 165 was "open at 5, drop to 3 in the last hour".
4. **The curve hid all of this.** It included the practice moves. It rose mainly because they were phased out, not because the agent played better.

### What changed

| Problem | Fix |
|---|---|
| Score of the whole week | Today's money, plus what a price cut is worth tomorrow |
| Random moves later in the day count against waiting | A decision is valued with the best known next move |
| Good moves are rarely tried | At most one random move per practice day, at a random hour, then the agent's own best play |
| Early mistakes stay in the average | Newer results count more, and the steps shrink over time |
| The curve includes practice moves | The curve shows best play only, on separate weeks |
| One training run | Five independent runs |

The result is tabular Q-learning in `src/brotstand/learner.py`, still in plain Python. No price is forbidden and no rule is built in.

### Why it is better now

![Revenue per day during training: five runs of the current agent end at 47.2, five runs of the first agent end between 39 and 42](artifacts/comparison/learning.svg)

I trained the first agent again, five times, on exactly the same 100,000 weeks per run as the current one. Both are scored without practice moves on the same validation weeks.

- **It learns more from the same weeks.** The first agent ends at 40.7 on average, the current one at 47.2. After 10,000 weeks the current one is already above everything the first one reaches in 100,000.
- **It is reliable.** The five runs of the first agent end between 39.28 and 42.14. The five current runs end between 47.18 and 47.23.
- **It sells the bread.** Red pays the full price all day, and the remaining loaves go to Blue in the last hour. Half as many loaves are thrown away.

It is not perfect. On 58 of 7,000 days it still drops to 2, in situations it met too rarely to judge well. The fixes were made together, so these numbers do not show how much each one adds.

### What I learned

- **Check the learning signal before the settings.** Two rounds of new settings did not repair a score that was mostly noise.
- **Watch what the agent does, not only its average.** 44.47 looked fine. 901 days at price 2 did not.
- **Measure best play, not practice.** A rising curve is no proof of learning.
- **One run proves little.** The first agent varies by almost 3 a day between runs.
- **Keep the test weeks out of every choice.** The second attempt was tuned on them, so its 44.05 is not a clean test. Now there are three separate sets: training, validation and held-out.
- **Compare with a simple rule.** Without it, 44.47 would have passed as a success.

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

Train the first agent on the same weeks and redraw the comparison, about 7 minutes:

```
PYTHONPATH=src .venv/Scripts/python -m brotstand.compare --out artifacts/comparison_check
```

The first agent as it was published:

```
PYTHONPATH=src .venv/Scripts/python -m brotstand.train --weeks 300000 --eval-weeks 1000 --out artifacts/montecarlo
```

On macOS or Linux, use `.venv/bin/python`. In PowerShell, set `$env:PYTHONPATH = "src"` first and leave the prefix out. The page reads `artifacts/replay.json` and `artifacts/rise_day.json`.

## Author

Leander Steffan
