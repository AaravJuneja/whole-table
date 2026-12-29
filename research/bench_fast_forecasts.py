# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE
"""Compare the existing three-stage forecast with the experimental method on development data."""

import argparse
from collections import defaultdict
from datetime import date
from functools import partial
import os
from pathlib import Path
from statistics import median
from time import perf_counter, process_time
from unittest.mock import patch

import numpy as np

from . import domestic, europe, fast_forecasts
from .sealed import Seasons, TIERS, abroad, league


def timed(function, *args):
    wall, cpu = perf_counter(), process_time()
    result = function(*args)
    return result, (perf_counter() - wall, process_time() - cpu)


def measure(seasons, year, repeats, divisions):
    past, now, members = seasons.load(year, False)
    wide, current, rosters = seasons.load(year, True)
    if divisions:
        def keep(row):
            f = row[0]
            return f.home_division in divisions and f.away_division in divisions

        past, now, wide, current = (list(filter(keep, rows)) for rows in (past, now, wide, current))
        members, rosters = ({k: d for k, d in rows.items() if d in divisions} for rows in (members, rosters))
    train = [r for r in past if r[0].day < date(year, 6, 10)]
    fixtures = [f for f, *_ in now]
    targets = [f for f, *_ in current if abroad(f) or league(f)]
    samples = defaultdict(list)

    def fit():
        return domestic.fit(domestic.Domestic(train, fixtures, members, year, TIERS, 'clue'))[2]

    warmup = domestic.Domestic(train, fixtures, members, year, TIERS, 'clue')
    x0 = np.zeros(len(warmup.location))
    domestic.conditional(warmup, x0)
    fast_forecasts.conditional(warmup, x0)
    del warmup

    weeks = {(f.day - date(year, 7, 1)).days // 7 for f in targets}
    print(year, 'settings rows, wide history rows, season rows, targets, updates:',
          len(train), len(wide), len(current), len(targets), len(weeks), flush=True)
    for i in range(repeats):
        answers = {}
        for fast in ((False, True) if i % 2 == 0 else (True, False)):
            whole = perf_counter()
            if fast:
                with patch.object(domestic, 'conditional', partial(fast_forecasts.conditional, ordering=fast_forecasts.Ordering())):
                    x, settings_time = timed(fit)
                spreads, spread_time = timed(fast_forecasts.learn_spreads, wide, rosters, year, TIERS, x)
                with patch.object(europe, 'probabilities', fast_forecasts.probabilities):
                    p, weekly_time = timed(europe.weekly, wide, current, targets, rosters, TIERS, year, x, spreads)
            else:
                x, settings_time = timed(fit)
                spreads, spread_time = timed(europe.learn_spreads, wide, rosters, year, TIERS, x)
                p, weekly_time = timed(europe.weekly, wide, current, targets, rosters, TIERS, year, x, spreads)
            name = 'fast' if fast else 'original'
            stages = dict(settings=settings_time, spreads=spread_time, weekly=weekly_time,
                          whole=(perf_counter() - whole, settings_time[1] + spread_time[1] + weekly_time[1]))
            print(i + 1, name, 'wall and CPU seconds:', stages, flush=True)
            samples[name].append(stages)
            answers[fast] = x, spreads, p
        old_x, old_spreads, old_p = answers[False]
        new_x, new_spreads, new_p = answers[True]
        if old_spreads.keys() != new_spreads.keys():
            raise AssertionError('The two methods learned spreads for different divisions')
        print('maximum absolute deltas for settings, spreads, probabilities:',
              [np.max(np.abs(old_x - new_x)).item(),
               max(abs(old_spreads[key] - new_spreads[key]) for key in old_spreads),
               np.max(np.abs(old_p - new_p)).item()], flush=True)
    for name, pairs in samples.items():
        print(name, 'wall median, min, max:', {
            stage: tuple(round(f([sample[stage][0] for sample in pairs]), 3) for f in (median, min, max))
            for stage in ('settings', 'spreads', 'weekly', 'whole')}, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('development', type=Path)
    parser.add_argument('year', type=int, choices=range(2004, 2012))
    parser.add_argument('--repeats', type=int, default=2)
    parser.add_argument('--divisions', nargs='+')
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('repeats must be positive')
    threads = {name: os.environ.get(name) for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'FLEXIBLAS_NUM_THREADS')}
    if any(value != '1' for value in threads.values()):
        parser.error('set OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 FLEXIBLAS_NUM_THREADS=1 before starting Python')
    print('Thread limits:', threads, '| Warm-up: one untimed settings conditional per path', flush=True)
    measure(Seasons(args.development), args.year, args.repeats, args.divisions)


if __name__ == '__main__':
    main()
