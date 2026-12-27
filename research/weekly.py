"""Experimental weekly forecasts. Club strengths are refitted during the season with the July settings held fixed."""

from datetime import date, timedelta

import numpy as np
from scipy.sparse.linalg import splu
from scipy.special import expit

from .domestic import Domestic, VERSIONS, conditional, league


NODES, WEIGHTS = np.polynomial.hermite_e.hermegauss(21)
WEIGHTS = WEIGHTS / WEIGHTS.sum()


def probabilities(net, x):
    """Home, draw and away chances for the target fixtures, integrated over the fitted strengths."""
    state, precision, _ = conditional(net, x)
    design = net.design[net.count:].tocsc()
    variance = np.asarray(design.multiply(splu(precision.tocsc()).solve(design.T.toarray()).T).sum(1)).ravel()
    if net.shots:
        h = net.settings(x)
        variance = variance + (h[9] * np.exp(h[8]))**2
    threshold = state[net.threshold_index[net.count:]][:, None]
    gap = (design @ state)[:, None] + np.sqrt(variance)[:, None] * NODES
    home, away = expit(gap - threshold) @ WEIGHTS, expit(-gap - threshold) @ WEIGHTS
    return np.column_stack([home, 1 - home - away, away])


def weekly(train, season, targets, tiers, year, version, settings, days=7):
    """Forecast each target from the matches played before its update day.

    `train` and `season` hold (Fixture, capped home margin, log shot ratio or None) for the earlier seasons and this one.
    `settings` are the fitted values that `domestic.forecast` returns in July. Updates start on 1 July.
    """
    start = date(year, 7, 1)
    if version not in VERSIONS or not targets or days < 1:
        raise ValueError('Expected a supported version, targets and a positive interval')
    if any(f.season >= year or f.day >= start for f, _, _ in train) or any(f.season != year for f, _, _ in season):
        raise ValueError('Matches in the wrong season')
    if any(f.season != year or f.day < start or not league(f) for f in targets):
        raise ValueError('Invalid target')
    membership = {}
    for f in [f for f, _, _ in [*train, *season]] + list(targets):
        for c, d in ((f.home, f.home_division), (f.away, f.away_division)):
            if d and (d not in tiers or membership.setdefault((f.season, c), d) != d):
                raise ValueError('Unknown or conflicting division')
    weeks = {}
    for i, f in enumerate(targets):
        weeks.setdefault((f.day - start).days // days, []).append(i)
    p = np.empty((len(targets), 3))
    for week, rows in sorted(weeks.items()):
        update = start + timedelta(week * days)
        seen = [*train, *(r for r in season if r[0].day < update)]
        net = Domestic(seen, [targets[i] for i in rows], membership, year, tiers, version)
        p[rows] = probabilities(net, (np.array(settings) - net.location) / net.width)
    return p
