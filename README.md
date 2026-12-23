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

The page starts on **Learned**, the trained agent. **Search** is the later comparison. Both play the same held-out week.

## Results

| Result | Revenue per day |
|---|---|
| Search | **47.43** |
| Learned, first Monte Carlo agent | 44.47 |
| Always 5, a check | 39.93 |
| Price 4, then 3 at hour 4 | 37.89 |
| Always 3 | 36.00 |
| Always 4 | 31.94 |

Every number uses the same 1,000 held-out weeks, seeds 9,000,000 to 9,000,999. Those seeds were kept out of Monte Carlo training and out of the search.

Search scores higher. It is a comparison of short rules, and the page does not present it as the trained policy.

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

## What the learner found

The first learner played 300,000 weeks with first-visit Monte Carlo, seeds 1,000,000 to 1,299,999. It opens at 5 and often drops to 3 later. On the test days it still drops to 2 on 901 of 7,000 days and raises the price on 208 days. Blue already buys at 3, so a drop to 2 gives away money. After about week 210,000 the training curve stayed near 43.4. More weeks with the same learner did not fix that.

Two later Monte Carlo attempts did not beat 44.47. The second scored 44.05, and that number is not a clean test, because intermediate trials were scored on the held-out weeks. The third scored 41.20.

## Why a search follows

The stand allows one morning price and at most one later change. That is a short list of rules. Search compared 565 of them on 1,000 training weeks, seeds 1,000,000 to 1,000,999, and kept the best: open at 5 and drop to 3 in the last hour. Price 2 stayed in the list and lost. On the test days this rule drops to 2 on 0 days.

The same rule was already known as a hand comparison, and it scored 47.43 there too. Search did not invent it. It shows which short rule led the training weeks after the learner failed to hold that rule reliably.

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

The published page already contains the recorded weeks. Retraining is optional.

Search writes into `artifacts/` and will overwrite the published page files unless `--out` points somewhere else:

```
PYTHONPATH=src .venv/Scripts/python -m brotstand.search --select-weeks 1000 --eval-weeks 1000 --out artifacts/search_check
```

The original Monte Carlo run:

```
PYTHONPATH=src .venv/Scripts/python -m brotstand.train --weeks 300000 --eval-weeks 1000 --out artifacts/montecarlo
```

On macOS or Linux, use `.venv/bin/python` and `PYTHONPATH=src`. The page itself reads `artifacts/replay.json` and `artifacts/rise_day.json`.

## Author

Leander Steffan
