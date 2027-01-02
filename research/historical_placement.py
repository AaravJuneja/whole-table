# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Register and place an individual historical season in its own directory.

python -m research.historical_placement <audit|plan|try|judge|run> <folder> [world]
See EXPERIMENTS.md for the decision rule.
"""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
import fcntl
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from model.inputs import CONTINENTAL, CROSS_TIER, Fixture, VENUES
from model.strength import NEUTRAL
from . import placing
from .fresh import published, write
from .worlds import commit, versions, token


YEAR = 2023
SEED = 2026123010
EXPANSION = (*placing.OURS, 'B1', 'T1')
SEALED_YEARS = (2016, 2017, 2018)


@dataclass(frozen=True, slots=True)
class HistoricalFixture(Fixture):
    """Fixture-level attendance and any change in who played at home."""

    closed_minutes: int
    home_sign: int = 1

    def __post_init__(self):
        if type(self.closed_minutes) is not int or self.closed_minutes not in (0, 45, 90):
            raise ValueError(f'Invalid closed-door minutes: {self.key}')
        if type(self.home_sign) is not int or self.home_sign not in (-1, 1):
            raise ValueError(f'Invalid home designation: {self.key}')
        if self.home_sign == -1 and (self.competition in CONTINENTAL | CROSS_TIER
                                     or self.venue in NEUTRAL or self.home.split(':')[0] != self.away.split(':')[0]):
            raise ValueError(f'Only a domestic league game can use the visiting club’s home ground: {self.key}')

    @property
    def home_effect(self):
        closed = self.closed_minutes // 90 if self.closed_minutes != 45 else 0.5
        return self.home_sign, self.home_sign * closed


def load(body, year=YEAR, *, ours=placing.OURS):
    given = json.loads(body)
    rows = []
    for season, day, *fields, margin, shot in given['matches']:
        fixture_type = Fixture if len(fields) == 8 else HistoricalFixture
        rows.append((fixture_type(season, date.fromisoformat(day), *fields), margin, shot))
    window = range(year - placing.YEARS + 1, year + 1)
    if {f.season for f, *_ in rows} != set(window):
        raise ValueError(f'Expected five seasons ending in {year}/{(year + 1) % 100:02d}')
    fixtures = [f for f, *_ in rows]
    if len({f.key for f in fixtures}) != len(fixtures):
        raise ValueError('Duplicate fixture')
    domestic_counts = Counter()
    for f, margin, shot in rows:
        end = date(2020, 9, 1) if f.season == 2019 else date(f.season + 1, 7, 1)
        start = date(f.season, 6, 10) if f.competition in CONTINENTAL else date(f.season, 7, 1)
        phases = ('main', 'qualifying') if f.competition in CONTINENTAL else ('main',)
        if not start <= f.day < end or f.phase not in phases or f.venue not in VENUES:
            raise ValueError(f'Unexpected fixture date, phase or venue: {f.key}')
        if f.home == f.away or type(margin) is not int or not -3 <= margin <= 3 or (shot is not None and not np.isfinite(shot)):
            raise ValueError(f'Invalid played score or shot ratio: {f.key}')
        if shot is not None and isinstance(f, HistoricalFixture) and f.home_sign == -1:
            raise ValueError(f'The shot model does not support a reversed home designation: {f.key}')
        if f.competition not in CONTINENTAL | CROSS_TIER and not f.competition == f.home_division == f.away_division:
            raise ValueError(f'League match outside season membership: {f.key}')
        if f.competition in ours:
            domestic_counts[f.season, f.competition] += 1
    placing.members(rows)
    if not all(domestic_counts[y, d] for y in window for d in ours):
        raise ValueError('Every division must have league matches in every season')
    return (rows, defaultdict(lambda: 1, given['tiers']), np.array(given['settings']), np.array(given['cover']),
            {tuple(key.split('|')): value for key, value in given['centers'].items()})


def audit(rows, year=YEAR, *, ours=placing.OURS):
    """Count eligibility and test the schedule without using the scores or shot values."""
    fixtures = [placing.own(f, ours) for f, *_ in rows]
    ledger, _ = placing.cut_ledger(fixtures, ours)
    cuts = {key: dict(connected=len(cut['components']) == 1,
                      direct=cut['direct_after_cut'][key.removeprefix('cut:club:').upper()]['matches'])
            for key, cut in ledger['cuts'].items() if key.startswith('cut:club:')}
    cups = Counter((f.season, low) for f in fixtures for low, high in placing.PAIRS.items()
                   if f.competition in CROSS_TIER and {f.home_division, f.away_division} == {low, high})
    by_season = {y: {low: cups[y, low] for low in placing.PAIRS}
                 for y in range(year - placing.YEARS + 1, year + 1)}
    cup_years = by_season if year in SEALED_YEARS or ours == EXPANSION else (year,)
    joined = len(ledger['components']) == 1
    check = dict(connected=joined, club_cuts=cuts, cross_tier_cups=by_season,
                  passed=joined and len(cuts) == len(ours)
                 and all(c['connected'] and c['direct'] > 0 for c in cuts.values())
                  and all(n > 0 for cup_year in cup_years for n in by_season[cup_year].values()))
    if year == 2019:
        annotated = [f for f, *_ in rows if isinstance(f, HistoricalFixture)]
        counts = Counter(f.closed_minutes for f in annotated if f.season == year)
        check['context'] = dict(annotated=len(annotated), closed=counts[90], partly_closed=counts[45],
                                reversed_hosts=sum(f.home_sign == -1 for f in annotated))
        check['passed'] = check['passed'] and counts[90] > 0 and counts[45] == 1
    return check


def read_result(path, made):
    found = json.loads(path.read_bytes())
    if found.pop('made') != made:
        raise ValueError(f'Result belongs to another plan or world: {path.name}')
    return found


def save(path, made, work, *, seal_at_start=False):
    """Count non-finite numerical output as a failed attempt before saving."""
    def checked():
        if seal_at_start:
            # placing.save holds the result lock before calling this function.
            marker = path.with_suffix('.started.json')
            if marker.exists():
                raise ValueError(f'{path.stem} already started; recover its result or withhold the comparison')
            write(marker, made)
        result = placing.plain(work())
        try:
            json.dumps(result, allow_nan=False)
        except ValueError as error:
            raise ArithmeticError('Non-finite placement result') from error
        return result

    return placing.save(path, made, checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=('audit', 'plan', 'try', 'judge', 'run'))
    parser.add_argument('folder', type=Path)
    parser.add_argument('world', type=int, nargs='?')
    parser.add_argument('--year', type=int, default=YEAR)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--plan', help='The published plan digest expected by the launcher')
    parser.add_argument('--expansion', action='store_true', help='Use the separate 2025/26 eleven-division comparison')
    args = parser.parse_args()
    if args.expansion and args.year != 2025:
        parser.error('The expansion rule is only for 2025/26')
    ours = EXPANSION if args.expansion else placing.OURS
    if args.year != YEAR and args.seed is None and args.step != 'audit':
        parser.error('A separate historical season requires an explicit seed')
    seed = SEED if args.seed is None else args.seed
    if args.step == 'try':
        if args.world not in range(placing.TRIES):
            parser.error(f'Choose a world from 0 to {placing.TRIES - 1}')
    elif args.world is not None:
        parser.error('Only try accepts a world number')
    seal_at_start = args.year in SEALED_YEARS or args.expansion
    detailed_checks = args.year == 2019 or seal_at_start
    if detailed_checks and args.step in ('try', 'judge', 'run') and args.plan is None:
        parser.error('Execution requires the published plan digest')
    body = (args.folder / 'matches.json').read_bytes()
    rows, tiers, settings, cover, centers = load(body, args.year, ours=ours)
    check = audit(rows, args.year, ours=ours)
    if args.step == 'audit':
        print(json.dumps(check, indent=2))
        return
    if not check['passed']:
        raise ValueError('The schedule did not clear the registered input checks')
    made = dict(commit=commit(), input=sha256(body).hexdigest(), year=args.year, seed=seed, worlds=placing.TRIES, versions=versions())
    if args.expansion:
        made['divisions'] = list(ours)
    key = token(made)
    if args.plan is not None and args.plan != key:
        raise ValueError('The supplied plan digest does not match this runner and input')
    folder = args.folder / key
    if args.step == 'plan':
        folder.mkdir(exist_ok=True)
        plan = folder / 'plan.json'
        if not plan.exists():
            write(plan, made)
        elif json.loads(plan.read_bytes()) != made:
            raise ValueError('The saved plan changed')
        print(json.dumps(made), key)
        return
    if json.loads((folder / 'plan.json').read_bytes()) != made:
        raise ValueError('The saved plan changed')
    published(key)
    judgment = folder / 'invented.json'
    real = folder / 'real.json'
    if args.step in ('try', 'judge'):
        with (folder / 'worlds.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_SH if args.step == 'try' else fcntl.LOCK_EX)
            if judgment.exists():
                raise ValueError('The invented seasons have already been judged; recover any missing world files')
            if real.exists() or real.with_suffix('.started.json').exists():
                raise ValueError('The real fit already started; recover the missing invented judgment')
            if judgment.with_suffix('.started.json').exists():
                raise ValueError('The judgment already started; recover the missing invented judgment')
            if args.step == 'try':
                save(folder / f'world-{args.world}.json', made | {'world': args.world},
                     lambda: placing.attempt(rows, tiers, settings, cover, centers, seed, args.year, args.world, ours=ours))
            else:
                worlds = [read_result(folder / f'world-{n}.json', made | {'world': n}) for n in range(placing.TRIES)]
                found = save(judgment, made, lambda: placing.tried(worlds, count_failed_divisions=detailed_checks, ours=ours),
                             seal_at_start=seal_at_start)
                print(json.dumps(found, indent=2))
    elif args.step == 'run':
        if not read_result(judgment, made)['passed']:
            raise ValueError('The invented seasons did not pass')
        found = save(real, made, lambda: placing.run(rows, tiers, cover, seed, args.year, separate_sampler=detailed_checks, ours=ours),
                     seal_at_start=seal_at_start)
        print(json.dumps({k: v for k, v in found.items() if k in ('limits', 'checks_passed', 'error')}, indent=2))


if __name__ == '__main__':
    main()
