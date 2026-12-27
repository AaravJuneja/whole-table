"""Daily Elo benchmark. Ratings are in logits and move after every match day, using goals and shots."""

from collections import defaultdict
from itertools import groupby
from math import exp

import numpy as np

from .domestic import league


NAMES = ('step', 'home', 'slope', 'threshold', 'margin', 'early', 'carry', 'entrant', 'mover',
         'shot_step', 'shot_home', 'shot_slope', 'relegated')
TIER_GAP = 150 / 174
PLAIN = dict(step=15 / 174, home=65 / 174, slope=.86, threshold=.61, margin=.6, early=0., carry=1., entrant=-40 / 174,
             mover=0., shot_step=0., shot_home=.2, shot_slope=.5, relegated=-40 / 174)


def logistic(x):
    return 1 / (1 + exp(-max(-30., min(30., x))))


def enter(ratings, last, rosters, tiers, s, below):
    """Carry ratings over the summer, relative to the returning members of each division."""
    updated = {}
    for div, clubs in rosters.items():
        known = [c for c in clubs if c in ratings]
        mean = sum(ratings[c] for c in known) / len(known) if known else -TIER_GAP * (tiers[div] - 1)
        for c in clubs:
            if c not in ratings:
                updated[c] = mean + (s['relegated' if div in below else 'entrant'] if known else 0)
            else:
                moved = tiers[last[c]] - tiers[div]  # positive after promotion
                updated[c] = mean + s['carry'] * (ratings[c] - mean) + s['mover'] * moved
    ratings.update(updated)
    last.update((c, div) for div, clubs in rosters.items() for c in clubs)


def elo(rows, tiers, settings, below=(), clubs=None):
    """Home, draw and away chances before each league match, in the order given.

    `rows` hold (Fixture, capped home margin, log shot ratio or None). A forecast uses results from earlier days only.
    New clubs in the divisions named in `below` mostly come down from a stronger one that `rows` leave out.
    `clubs` adds full club lists by season and division, for a season that has only just begun.
    """
    s = {**PLAIN, **settings}
    if any(not league(f) for f, _, _ in rows):
        raise ValueError('Expected league matches')
    order = sorted(range(len(rows)), key=lambda i: (rows[i][0].season, rows[i][0].day))
    ratings, last, p = {}, {}, np.empty((len(rows), 3))
    for year, season in groupby(order, key=lambda i: rows[i][0].season):
        season = list(season)
        rosters, played = defaultdict(dict), defaultdict(int)
        for f in sorted((rows[i][0] for i in season), key=lambda f: f.key):
            rosters[f.competition].update({f.home: None, f.away: None})
        for div, names in (clubs or {}).get(year, {}).items():
            rosters[div].update(dict.fromkeys(names))
        enter(ratings, last, rosters, tiers, s, below)
        for _, day in groupby(season, key=lambda i: rows[i][0].day):
            changes = []
            for i in day:
                f, margin, shots = rows[i]
                gap = ratings[f.home] - ratings[f.away]
                x = s['slope'] * (gap + s['home'])
                home, away = logistic(x - s['threshold']), logistic(-x - s['threshold'])
                p[i] = home, 1 - home - away, away
                result = 1 if margin > 0 else .5 if margin == 0 else 0
                change = s['step'] * max(1, abs(margin))**s['margin'] * (result - logistic(gap + s['home']))
                if shots is not None:
                    change += s['shot_step'] * (shots - s['shot_home'] - s['shot_slope'] * gap)
                changes.append((f.home, f.away, change))
            for home, away, change in changes:
                for club, sign in ((home, 1), (away, -1)):
                    ratings[club] += sign * change * (1 + s['early'] * exp(-played[club] / 8))
                    played[club] += 1
    return p
