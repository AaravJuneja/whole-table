# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Write the site's club comparisons: how strong each club is inside its own division, and its chances against every other club there.

It uses the weekly model and the settings behind our live forecasts, with every result we have downloaded. It never compares divisions, and
never changes the record that live.py keeps.
"""

import argparse
import fcntl
import json
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.linalg import cholesky, solve_triangular
from scipy.special import expit

from model.inputs import digest
from model.placement import slug
from research import live, scores
from research.domestic import Domestic, conditional
from research.predictions import LEAGUES, Shelf
from research.weekly import NODES, WEIGHTS, probabilities


DRAWS = 2000
SEED = 2026122901
CODE = 'research/clubs.py', 'research/club_names.json', 'research/predictions.py', 'research/scores.py', 'model/placement.py'


def network(history, current, year, rosters, pairs, day):
    """The weekly model with every result so far. The targets are `pairs` of (division, home, away) on `day`."""
    rows = [r for y in range(year - 4, year) for r in live.rows_of(y, history[y])]
    membership = {(f.season, c): f.competition for f, _, _ in rows for c in (f.home, f.away)}
    membership |= {(year, c): div for div, clubs in rosters.items() for c in clubs}
    targets = [live.fixture(year, [day.isoformat(), *pair]) for pair in pairs]
    return Domestic([*rows, *live.rows_of(year, current)], targets, membership, year, live.TIERS, 'clue')


def simulate(net, x, rng, draws=DRAWS):
    """Model runs of every state, one per column."""
    mean, precision, _ = conditional(net, x)
    return mean[:, None] + solve_triangular(cholesky(precision.toarray(), lower=True).T, rng.standard_normal((len(mean), draws)))


def shares(net, x, states, sizes):
    """Each club's share of points against the others in its division, home and away averaged, by model run. One array per division.

    The targets of `net` must be every ordered pair of clubs, division by division."""
    h = net.settings(x)
    noise, found, start = h[9] * np.exp(h[8]) * NODES, [], 0
    for n in sizes:
        rows = slice(net.count + start, net.count + start + n * (n - 1))
        gap, threshold = net.design[rows] @ states, states[net.threshold_index[rows]]
        if not (threshold > 0).all():
            raise ArithmeticError('Nonpositive draw threshold')
        # A match's own luck in shots isn't part of a club's strength, so average over it.
        home = sum(w * (1 + expit(gap + e - threshold) - expit(-gap - e - threshold)) / 2 for e, w in zip(noise, WEIGHTS, strict=True))
        table = np.zeros((n, n, states.shape[1]))
        table[~np.eye(n, dtype=bool)] = home
        start += n * (n - 1)
        found.append((table.sum(1) + n - 1 - table.sum(0)) / (2 * (n - 1)))
    return found


def ranges(points):
    """The central 90% of each club's shares."""
    return np.quantile(points, (.05, .95), axis=1)


def places(points):
    """The central 90% of each club's places."""
    place = 1 + (points[None] > points[:, None]).sum(1)
    return np.quantile(place, (.05, .95), axis=1, method='inverted_cdf')


def ahead(points):
    """How often the row club is stronger than the column club."""
    return (points[:, None] > points[None]).mean(2)


def square(values, n):
    """One value for every ordered pair as rows and columns, with nothing on the diagonal."""
    values = iter(np.round(values, 4).tolist())
    return [[None if i == j else next(values) for j in range(n)] for i in range(n)]


def export(history, current, year, rosters, settings, day):
    """Every club and pair in our nine divisions, by the site's names for them."""
    keys = scores.names('footballData')
    if missing := [club for div in LEAGUES for club in rosters[div] if club not in keys]:
        raise ValueError(f'Add these clubs to club_names.json: {missing}')
    latest = {div: max((day for (day, played, *_), *_ in current if played == div), default=None) for div in LEAGUES}
    if None in latest.values():
        raise ValueError('A division has no results yet')
    ids = {club: slug(keys[club]) for div in LEAGUES for club in rosters[div]}
    clubs = {div: sorted(rosters[div], key=ids.get) for div in LEAGUES}
    pairs = [(div, home, away) for div in LEAGUES for home in clubs[div] for away in clubs[div] if home != away]
    net = network(history, current, year, rosters, pairs, day)
    x = (np.array(settings) - net.location) / net.width
    chances = probabilities(net, x)
    if not (chances > 0).all() or not np.allclose(chances.sum(1), 1):
        raise ArithmeticError('Invalid chances')
    states, leagues, start = simulate(net, x, np.random.default_rng([SEED, year])), [], 0
    for (div, name), points in zip(LEAGUES.items(), shares(net, x, states, [len(clubs[div]) for div in LEAGUES]), strict=True):
        n = len(points)
        (low, high), (best, worst) = ranges(points).round(4).tolist(), places(points).tolist()
        value, off = points.mean(1).round(4).tolist(), ~np.eye(n, dtype=bool)
        leagues.append(dict(id=name, asOf=latest[div], chances=square(chances[start:start + n * (n - 1)], n), ahead=square(ahead(points)[off], n),
                            clubs=[dict(id=ids[club], strength=dict(value=value[i], low=low[i], high=high[i]),
                                        rank=dict(best=best[i], worst=worst[i], of=n)) for i, club in enumerate(clubs[div])]))
        start += n * (n - 1)
    return dict(version=1, season=f'{year}/{(year + 1) % 100:02d}', asOf=max(latest.values()), leagues=leagues)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with (live.STORE / 'running').open('a') as gate:
        fcntl.flock(gate, fcntl.LOCK_SH)  # wait for live.py to finish writing
        now = datetime.now(timezone.utc)
        batch = live.load_batches(live.BRANCH)[0][-1]
        year = live.season(date.fromisoformat(batch['matches'][0]['date']))
        season = live.BRANCH / f'season-{year}.json'
        frozen = json.loads(season.read_text())
        shelf = Shelf(live.STORE / 'site.json', now)  # predictions.py has just refreshed these files
        files = {div: shelf.newest(live.season_file(year, div), sha, batch['made']) for div, sha in batch['sources'].items() if div != 'fixtures'}
        day = now.astimezone(live.LONDON).date()
        # The model lets strengths drift at the new year, so the same results give new chances then.
        used = [files, digest(season), day.year, *(digest(live.ROOT / file) for file in (*live.CODE, *CODE))]
        inputs = sha256(json.dumps(used, sort_keys=True).encode()).hexdigest()
        try:
            if json.loads(args.output.read_text())['inputs'] == inputs:
                return
        except (FileNotFoundError, ValueError, KeyError):
            pass  # no usable copy yet
        current = live.stored(year, files)
        history = {y: live.stored(y, frozen['history'][str(y)]) for y in range(year - 4, year)}
    found = export(history, current, year, frozen['rosters'], frozen['settings']['clue'], day) | {'inputs': inputs}
    part = args.output.with_suffix('.part')
    part.write_text(json.dumps(found, ensure_ascii=False, allow_nan=False) + '\n')
    part.replace(args.output)


if __name__ == '__main__':
    main()
