# Newer forecast models

`clue` is our leading development model for league matches. It estimates home win, draw and away win probabilities. The [benchmark and recheck](../EXPERIMENTS.md#domestic-forecast-recheck-27-december-2026) explain why we chose it and where it still misses. The [original ranking engine](../model) and its publication rules are unchanged.

**Status:** experimental. The weekly version [passed its one-time test](../EXPERIMENTS.md#result-passed-28-december-2026) on 47,886 matches in 13 divisions, against Elo, a simpler weekly model and its own July forecasts. That test used past seasons, so it doesn't prove live accuracy, and it says nothing about strength between leagues. A version that also uses European matches [passed a separate one-time test](../EXPERIMENTS.md#sealed-test-result-29-december-2026) on 4,835 UEFA matches. That version now [ranks the leagues](../EXPERIMENTS.md#the-three-real-seasons-result-of-29-december-2026), after passing its simulations and the checks on each league's place.

Forecasts made once in July are a different matter. They [failed their registered test](../EXPERIMENTS.md#july-confirmation-result-of-27-december-2026). `clue` had the lowest log loss, but its lead over the simpler `curve` was not clear, and its forecasts for top and middle clubs were further off than the original model's.

## Try it with invented matches

From the repository root, with Python 3.13 and [uv](https://docs.astral.sh/uv/):

```sh
uv run --python 3.13 --with numpy==2.5.5 --with scipy==1.18.1 python - <<'PY'
from datetime import date
from math import log
from model.inputs import Fixture
from research.domestic import forecast

def fixture(year, day, home, away):
    return Fixture(year, date(year, 9, day), 'L', 'Regular', 'XX:' + home, 'XX:' + away,
                   'L', 'L', 'nominal', 'main')

train = []
for year in range(2000, 2004):
    for day, (home, away, goals, hs, away_shots) in enumerate([
        ('A', 'B', 2, 15, 6), ('B', 'C', 0, 9, 7), ('C', 'A', -1, 10, 14),
        ('B', 'A', 0, 8, 10), ('C', 'B', 1, 11, 9), ('A', 'C', 1, 13, 7),
    ], 1):
        train.append((fixture(year, day, home, away), goals, log((hs + .5) / (away_shots + .5))))
targets = [fixture(2004, i, h, a) for i, (h, a) in enumerate(['AB', 'BC', 'CA', 'BA', 'CB', 'AC'], 1)]
probabilities, thirds, settings, gradient = forecast(train, targets, {'L': 1}, 2004, 'clue')
print(probabilities.round(4))
PY
```

Each training row has a fixture, the home goal difference capped at ±3 and the log shot ratio, or `None` if either count is missing or both are zero. Supply only earlier seasons. For the forecast season supply fixtures without results, in the order you want predictions. Club IDs start with a country code and a colon. Include each division in the tier dictionary. Thirds use mean expected points share over the supplied league schedule, so pass a whole season for that comparison. A win counts as one and a draw as half. The settings are fitted values; the final number is the largest absolute gradient at the solution.

Run the tests without downloading match data:

```sh
uv run --python 3.13 --with numpy==2.5.5 --with scipy==1.18.1 python -m unittest research.test_domestic research.test_elo research.test_provisional
```

## Update during the season

`weekly` refits every club's strength at a fixed interval and forecasts the matches before the next update. It keeps the settings fitted in July. `season` holds this season's results in the same form as `train`. Results from the update day onwards never reach a forecast, and a test rewrites them to check.

```python
from research.weekly import weekly
probabilities = weekly(train, season, targets, {'L': 1}, 2004, 'clue', settings, days=7)
```

## What the code does

- [domestic.py](domestic.py) fits all five versions. `base` uses the original win, draw and loss model with an approximate fit. `C` adds capped goal margins and different spread and persistence below the top flight. `curve` adds a quadratic term for continuing clubs. `N` starts from `C`, remembers returning clubs, uses shots jointly with margins and allows a January change. `clue` adds a fitted coefficient for a club's summer Elo relative to its division.
- [weekly.py](weekly.py) updates any version during the season. It is a separate forecast from the July versions, so it isn't part of the registered comparison between them. The [weekly benchmark](../EXPERIMENTS.md#weekly-updates-27-december-2026) uses seasons we had already seen.
- [fast_forecasts.py](fast_forecasts.py) is an experimental, faster way to calculate the same forecasts. Nothing live uses it yet. See [its guide](fast_forecasts.md).
- [elo.py](elo.py) is the tuned daily Elo we compare against. It updates after every match day from goals and, where recorded, shots. The [plan and settings](../EXPERIMENTS.md#a-stronger-elo-plan-of-27-december-2026) were published before scoring. Weekly `clue` [beat it clearly on older matches](../EXPERIMENTS.md#a-stronger-elo-result-of-27-december-2026), and by too little to be sure on recent ones.
- [confirm.py](confirm.py) ran the [weekly test](../EXPERIMENTS.md#weekly-confirmation-final-rule-of-28-december-2026): download, audit, freeze, prepare, lock, then score once. Each forecast runs in its own process with no network and never receives a later result. It needs the private match files.
- [europe.py](europe.py) puts 54 European top flights, the lower divisions we hold, the Liechtenstein Cup, the Champions League and the Europa League into one weekly `clue`, so that leagues can be compared. It [passed its one-time test](../EXPERIMENTS.md#sealed-test-result-29-december-2026) on 29 December 2026.
- [sealed.py](sealed.py) ran that test on 2012/13 to 2018/19: list the matches, download, join names, prepare, forecast, seal, then score once. Those seasons are used now and won't be scored again. Each step after the first needs hashes already published in the [experiment record](../EXPERIMENTS.md). It needs the private match files and `polars`.
- [sealed-matches.csv](sealed-matches.csv) lists that test's UEFA fixtures without scores. They come from [schochastics/football-data](https://github.com/schochastics/football-data) under [ODC Attribution 1.0](https://opendatacommons.org/licenses/by/1-0/).
- [scoring.py](scoring.py) holds the published conditions. It's kept outside the sealed files, so a scoring mistake could be fixed without changing a forecast, but only before any result was shown.
- [known.py](known.py) invents results from known strengths and fits the comparison with either CHOLMOD or SciPy. CHOLMOD uses the final Newton factor to project the covariance.
- [worlds.py](worlds.py) checks how often the comparison finds the known strengths. It saves the solver and BLAS versions in the plan, runs each world with CHOLMOD first and retries numerical failures from the same seed with SciPy. The counted run hasn't started.
- [live.py](live.py) forecasts newly listed matches in 22 divisions, publishes them on the [`forecasts`](https://github.com/AaravJuneja/whole-table/tree/forecasts) branch and holds the [one test they face](../EXPERIMENTS.md#forecasts-before-kickoff-rule-of-28-december-2026). It needs the private match files.
- [predictions.py](predictions.py) turns those forecasts into the site's Predictions page.
- [clubs.py](clubs.py) compares clubs inside their own division with the same weekly model, for the club pages. [club_check.py](club_check.py) tests its ranges and claims on invented seasons, with the counts of its two runs in [club-check.json](club-check.json) and [club-check-2.json](club-check-2.json).
- [provisional.py](provisional.py) exports the [provisional ranking](../EXPERIMENTS.md#provisional-ranking-27-december-2026) from the original engine's saved draws. It doesn't use the models here.
- [season.py](season.py) runs the original engine again for [2025/26](../EXPERIMENTS.md#provisional-ranking-for-202526-plan-of-28-december-2026) and [2026/27 so far](../EXPERIMENTS.md#provisional-ranking-for-202627-so-far-plan-of-28-december-2026), and exports both tables.
- [placing.py](placing.py) makes the ranking and its checks once per season, and [ranking.py](ranking.py) writes the files the site shows.
- [latest.py](latest.py) keeps the 2026/27 table up to date after matches. [scores.py](scores.py) reads new scores and decides [which ones count](../DATA.md#sources-of-the-provisional-table-for-202627-so-far), and [standings.py](standings.py) puts each league's clubs in order. It needs the private match files.
- [ranking_gate.py](ranking_gate.py) checks each candidate against the last successful site deployment and any attempt whose result is uncertain. A move over three percentage points needs an approval token for that fit and its deployment baseline. If the last deployed ranking snapshot is missing, recover it before publishing.
- [decision.py](decision.py) checks the original sample and every one-match change. Its output distinguishes passing the three original baseline comparisons (`nominal_pass`) from surviving the further requirements (`robust`). Only `candidate` identifies a version eligible for the separate domestic test.
- [fresh.py](fresh.py) is the project runner for the private Football-Data.co.uk files. It requires Linux, Bubblewrap, the pinned environment, and our saved development forecasts for the parity check. It does not fetch data. Each fit runs in a child that can see only the code, Python and the system libraries, with no network. It receives one training window and one score-free schedule. Preparation can read outcomes, as can the scorer once the digest of every locked forecast is in the pushed experiment record. Later training windows include earlier test seasons.

The retrospective forecasts use the actual fixtures and dates of past seasons. The July forecasts average 2,000 joint draws, and the weekly ones integrate over the uncertainty in club strengths directly. Both hold the settings at their fitted values, so neither covers uncertainty in the settings or the schedule. The experimental rankings use the separate comparison in `placing.py`.
