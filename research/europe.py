"""Experimental model for comparing leagues. It learns from every European league it is given, not only ours.

It is weekly `clue` with three changes: the settings come from our own leagues, each division has its own club spread,
and each country may do better or worse in UEFA matches than at home.
"""

from collections import defaultdict
from datetime import date, timedelta

import numpy as np
from scipy.sparse.linalg import splu

from model.inputs import CONTINENTAL
from .domestic import Domestic, conditional, margin_forms, matrix
from .weekly import probabilities


STRENGTH = 20  # club-seasons of evidence that a division's spread is ordinary
STEPS = 8


class Europe(Domestic):
    """`countries` turns the UEFA effect of each country on. Its size is `effect`, or the fitted UEFA deviation of single clubs."""

    def __init__(self, train, targets, membership, year, tiers, spreads=None, countries=True, effect=None):
        super().__init__(train, targets, membership, year, tiers, 'clue')
        self.spreads = dict(spreads or {})
        self.effect = effect
        nation = lambda c: c.split(':')[0]
        abroad = [(i, nation(f.home), nation(f.away)) for i, f in enumerate(self.fixtures)
                  if countries and f.competition in CONTINENTAL and nation(f.home) != nation(f.away)]
        self.add([('abroad', c) for c in sorted({c for _, *pair in abroad for c in pair})])
        shape = len(self.fixtures), len(self.index)
        for name in ('design', 'threshold_design'):
            getattr(self, name).resize(shape)
        self.extra.resize((self.count, len(self.index)))
        self.design = self.design + matrix([(i, self.index['abroad', c], w) for i, home, away in abroad
                                            for c, w in ((home, 1.), (away, -1.))], shape)
        self.forms = margin_forms(self, 3)

    def prior(self, x, shifts=None):
        a, mean, scale = super().prior(x, shifts)
        for key, i in self.index.items():
            if key[0] == 'abroad':
                scale[i] = np.exp(self.settings(x)[4]) if self.effect is None else self.effect
            elif key[0] == 'club' and key[1:] in self.membership:
                scale[i] *= self.spreads.get(self.membership[key[1:]], 1.)
        return a, mean, scale


def learn_spreads(rows, membership, year, tiers, x, countries=True):
    """Each division's club spread against the shared one, by expectation maximisation on matches before 10 June `year`.

    That is when the first UEFA qualifiers of the season can start."""
    net = Europe([r for r in rows if r[0].season < year and r[0].day < date(year, 6, 10)], [], membership, year, tiers, countries=countries)
    clubs, start = defaultdict(list), None
    for (year, club), division in net.membership.items():
        if year < net.final_season and ('club', year, club) in net.index:
            clubs[division].append(net.index['club', year, club])
    net.spreads = {}
    for _ in range(STEPS):
        start, precision, _ = conditional(net, x, start)
        a, mean, scale = net.prior(x)
        a, factor, found = a.tocsr(), splu(precision.tocsc()), {}
        for division, rows in clubs.items():
            part = a[rows]
            size = (part @ start - mean[rows])**2 + np.asarray(part.multiply(factor.solve(part.T.toarray()).T).sum(1)).ravel()
            size /= (scale[rows] / net.spreads.get(division, 1.))**2
            found[division] = float(np.sqrt((STRENGTH + size.sum()) / (STRENGTH + len(rows))))
        net.spreads = found
    return net.spreads


def weekly(train, season, targets, membership, tiers, year, x, spreads, countries=True, days=7):
    """Forecast each target from matches played before its update day. `x` are the July settings in standard units.

    `membership` holds every season's division lists. Leagues settle them before the season, so the caller states them
    rather than letting later fixtures reveal them here."""
    start, weeks = date(year, 7, 1), defaultdict(list)
    for f in [f for f, *_ in [*train, *season]] + list(targets):
        for club, division in ((f.home, f.home_division), (f.away, f.away_division)):
            if membership.get((f.season, club), '') != division:
                raise ValueError(f'{club} is not listed in {division or "no division"} in {f.season}')
    for i, f in enumerate(targets):
        if f.season != year:
            raise ValueError('Target from another season')
        weeks.setdefault((f.day - start).days // days, []).append(i)
    p = np.empty((len(targets), 3))
    for week, rows in sorted(weeks.items()):
        update = start + timedelta(week * days)
        seen = [r for r in [*train, *season] if r[0].day < update]
        net = Europe(seen, [targets[i] for i in rows], membership, year, tiers, spreads, countries)
        p[rows] = probabilities(net, x)
    return p
