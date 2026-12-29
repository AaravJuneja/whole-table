# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Known-answer check of clubs.py: invented seasons on the real schedule, where the true strength of every club is known.

Half of the seasons come from other settings than the ones the method uses, because the real ones aren't known exactly either.
They differ by as much as the league model's fit is unsure about the same settings.
Each half compares the clubs on three days: early in the season, at the end of December and just after the new year."""

import argparse
import json
from datetime import date
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.sparse.linalg import spsolve

from model.inputs import digest
from research import live
from research.clubs import CODE, ahead, network, places, ranges, shares, simulate
from research.domestic import Domestic
from research.known import margins
from research.predictions import LEAGUES
from research.worlds import INPUT


SEED = 2026122903
SEASONS = 90
DAYS = date(2026, 9, 1), date(2026, 12, 29), date(2027, 1, 2)  # clubs can drift at the new year, and no result shows it yet
CLEAR = .955
COVERED, WRONG = .85, .05


def invent(rows, membership, year, x, rng):
    """Replace every result and shot ratio, season by season because the model reads the results so far. Returns the true states too."""
    noise, done = {}, []
    for season in range(year - 4, year + 1):
        now = [r for r in rows if r[0].season == season]
        known = {k: d for k, d in membership.items() if k[0] <= season}
        net = Domestic([*done, *((f, 0, None if s is None else 0.) for f, _, s in now)], [], known, season, live.TIERS, 'clue')
        for k in net.index:
            while k not in noise or (k[0] in ('threshold', 'step') and noise[k] < -3):  # the model keeps these above zero
                noise[k] = rng.standard_normal()
        a, mean, scale = net.prior(x)
        state = spsolve(a.tocsc(), mean + scale * np.array([noise[k] for k in net.index]))
        h, first = net.settings(x), len(done)
        error = np.exp(h[8]) * rng.standard_normal(len(now))
        gap, line = net.design[first:] @ state, state[net.threshold_index[first:]]
        shot = np.exp(h[7]) * gap + net.extra[first:] @ state + error
        steps = np.cumsum([state[net.index['step', k]] for k in (2, 3)])
        goals = margins(gap + h[9] * error, [line, *(line + s for s in steps)], rng.random(len(now)))
        done += [(f, int(g), None if s is None else float(v)) for (f, _, s), g, v in zip(now, goals, shot, strict=True)]
    return done, dict(zip(net.index, state, strict=True))


def season(number, history, current, year, rosters, settings, cover):
    """One invented season: how many clubs and claims there were, and how many of the ranges and claims were right."""
    rng, moved, day = np.random.default_rng([SEED, number]), bool(number % 2), DAYS[number // 2 % 3]
    pairs = [(div, a, b) for div in LEAGUES for a in rosters[div] for b in rosters[div] if a != b]
    current = [row for row in current if row[0][0] < day.isoformat()]
    net = network(history, current, year, rosters, pairs, day)
    x = (np.array(settings) - net.location) / net.width
    true = x + (np.linalg.cholesky(cover) @ rng.standard_normal(len(x)) if moved else 0)
    rows = [(f, g, s) for f, g, s in zip(net.fixtures[:net.count], net.y, [None if np.isnan(s) else s for s in net.observed], strict=True)]
    made, state = invent(rows, net.membership, year, true, rng)
    fitted = Domestic(made, net.fixtures[net.count:], net.membership, year, live.TIERS, 'clue')
    sizes = [len(rosters[div]) for div in LEAGUES]
    answers = shares(fitted, true, np.array([state[k] for k in fitted.index])[:, None], sizes)
    found = dict(number=number, moved=moved, day=day.isoformat(), clubs=0, covered=0, placed=0, claims=0, wrong=0)
    for points, answer in zip(shares(fitted, x, simulate(fitted, x, rng), sizes), answers, strict=True):
        (low, high), (best, worst) = ranges(points), places(points)
        place, claims = places(answer)[0], ahead(points) >= CLEAR
        found['clubs'] += len(points)
        found['covered'] += int(((low <= answer[:, 0]) & (answer[:, 0] <= high)).sum())
        found['placed'] += int(((best <= place) & (place <= worst)).sum())
        found['claims'] += int(claims.sum())
        found['wrong'] += int((claims & (answer < answer.T)).sum())
    return found


def judge(seasons):
    total = {k: sum(s[k] for s in seasons) for k in ('clubs', 'covered', 'placed', 'claims', 'wrong')}
    report = dict(seasons=len(seasons), worst=min(s['covered'] / s['clubs'] for s in seasons), ranges=total['covered'] / total['clubs'], places=total['placed'] / total['clubs'],
                  claims=total['claims'] / len(seasons), wrong=total['wrong'] / max(total['claims'], 1))
    return report | {'passed': bool(report['ranges'] >= COVERED and report['places'] >= COVERED and report['wrong'] <= WRONG)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--seasons', type=int, default=SEASONS)
    args = parser.parse_args()
    batch = live.load_batches(live.BRANCH)[0][-1]
    year = live.season(date.fromisoformat(batch['matches'][0]['date']))
    frozen = json.loads((live.BRANCH / f'season-{year}.json').read_text())
    files = {div: sha for div, sha in batch['sources'].items() if div != 'fixtures'}
    inputs = sha256(json.dumps([files, frozen, *(digest(live.ROOT / file) for file in (*live.CODE, *CODE, 'research/club_check.py', 'research/known.py', INPUT))], sort_keys=True).encode()).hexdigest()
    saved = json.loads(args.output.read_text()) if args.output.exists() else dict(inputs=inputs, seasons=[])
    if saved['inputs'] != inputs:
        raise ValueError('The code or the matches changed since the first season')
    cover = np.array(json.loads(INPUT.read_text())['cover'])  # how unsure the league model's fit is about the same settings
    history = {y: live.stored(y, frozen['history'][str(y)]) for y in range(year - 4, year)}
    current, done = live.stored(year, files), saved['seasons']
    for number in range(len(done), args.seasons):
        done.append(season(number, history, current, year, frozen['rosters'], frozen['settings']['clue'], cover))
        args.output.write_text(json.dumps(saved, indent=1) + '\n')
        print(done[-1], flush=True)
    for first in range(min(6, len(done))):
        print('other settings' if first % 2 else 'right settings', DAYS[first // 2], judge(done[first::6]))


if __name__ == '__main__':
    main()
