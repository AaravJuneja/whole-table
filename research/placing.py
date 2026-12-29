# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Checks before the newer model may place a league: starting strength, removing evidence, second tiers and full sampling.

EXPERIMENTS.md holds the limits. A strength here is a division's average club minus the average of the other divisions, in Elo points.
"""

from collections import defaultdict
from datetime import date, timedelta

import numpy as np
from scipy import sparse
from scipy.special import expit, log_expit

from model.inputs import CROSS_TIER
from model.placement import cut_ledger
from .domestic import Domestic
from .europe import Europe
from .fast_forecasts import Ordering, factorized_conditional
from .known import ELO, members, own, places, roster_figures


SHIFT = 200


class Shifted(Europe):
    """The same model, with other prior means for the first season's divisions."""

    shifts = None

    def prior(self, x, shifts=None):
        return super().prior(x, self.shifts)


def against_others(n):
    """Rows that take the average of the others from each of `n` values."""
    return np.eye(n) - (1 - np.eye(n)) / (n - 1)


def strengths(net, ours):
    """Matrix from the model's states to each division's strength."""
    clubs, sizes = places(net, ours)
    ends = np.cumsum([0, *sizes])
    means = np.stack([clubs[a:b].mean(0) for a, b in zip(ends, ends[1:])])
    return sparse.csr_matrix(ELO * against_others(len(ours)) @ means)


def estimate(net, ours, x):
    """Each division's strength and its variance at fixed settings."""
    state, _, _, factor = factorized_conditional(net, x)
    design = strengths(net, ours)
    return design @ state, factor.projected_covariance(design).diagonal()


def starting(build, rows, ours, x, full):
    """How far each division's strength moves when its first-season level starts 200 Elo higher and lower."""
    found = {}
    for i, division in enumerate(ours):
        for sign in (1, -1):
            net = build(rows)
            net.shifts = {division: sign * SHIFT / ELO}
            found[division, sign] = float(estimate(net, ours, x)[0][i] - full[0][i])
    return found


def removed(build, rows, ours, x, full):
    """The move of every division's strength without each piece of evidence, and the change in its variance."""
    ledger, masks = cut_ledger([own(f, ours) for f, *_ in rows], ours)
    found = {}
    for name, keep in masks.items():
        value, variance = estimate(build([r for r, k in zip(rows, keep, strict=True) if k]), ours, x)
        found[name] = value - full[0], variance - full[1]
    return ledger, found


def sample(net, x, design, rng, draws, warmup=10, steps=3, start=None, ordering=None):
    """Draws of `design` times the states from the model's exact distribution at one setting, and the share of accepted moves.

    Hamiltonian Monte Carlo around the normal approximation: it follows the normal part exactly and corrects for the rest."""
    ordering = ordering or Ordering()
    center, _, _, factor = factorized_conditional(net, x, start, ordering=ordering)
    u, v, w, left, right, q, target, *_ = ordering.forms(net).evaluate(x)
    chol = factor._ready()
    order = np.argsort(chol.get_perm())

    def unwhiten(e):
        return center + chol.solve(e, system='Lt')[order]

    def rest(e):
        """Minus the log density beyond the normal part, and its slope."""
        z = unwhiten(e)
        if z[net.positive].min() <= 0:
            return np.inf, None
        a, b, c = u @ z + left, v @ z + right, w @ z
        error = q @ z - target
        value = .5 * error @ error - log_expit(a).sum() - log_expit(b).sum() - np.log(-np.expm1(-c)).sum() - .5 * e @ e
        slope = q.T @ error - u.T @ expit(-a) - v.T @ expit(-b) - w.T @ (1 / np.expm1(c))
        return value, chol.solve(slope[chol.get_perm()], system='L') - e

    e, found, taken = rng.standard_normal(len(center)) * .1, [], 0
    now, slope = rest(e)
    angle = np.pi / 2 / steps
    turn, back = np.cos(angle), np.sin(angle)
    for n in range(warmup + draws):
        p = rng.standard_normal(len(center))
        energy, y, force, value = now + .5 * (e @ e + p @ p), e, slope, now
        for _ in range(steps):
            p = p - angle / 2 * force
            y, p = turn * y + back * p, turn * p - back * y
            value, force = rest(y)
            if force is None:
                break
            p = p - angle / 2 * force
        if force is not None and np.log(rng.random()) < energy - value - .5 * (y @ y + p @ p):
            e, now, slope = y, value, force
            taken += n >= warmup
        if n >= warmup:
            found.append(design @ unwhiten(e))
    return np.array(found), taken / draws, center


def exact(rows, ours, tiers, x, cover, spreads, rng, points=400, draws=10, effect=None, countries=True):
    """The comparison without the normal approximation: `points` settings instead of eight, and exact draws at each one.

    Returns draws of the shares by setting, and the lowest share of accepted moves."""
    year = max(f.season for f, *_ in rows)
    net = Europe(rows, [], members(rows), year, tiers, spreads, countries, effect)
    design, sizes = places(net, ours)
    design, ordering = sparse.csr_matrix(design), Ordering()
    half = rng.standard_normal((points // 2, len(x))) @ np.linalg.cholesky(cover).T
    start, found, accepted = None, [], []
    for point in x + np.concatenate([half, -half]):
        drawn, taken, center = sample(net, point, design, rng, draws, start=start, ordering=ordering)
        start = center if start is None else start
        found.append(roster_figures(drawn[:, :-2], drawn[:, -2], drawn[:, -1], sizes))
        accepted.append(taken)
    return np.array(found), min(accepted)


def second_tiers(rows, pairs, tiers, x, spreads, rng, countries=True, draws=4000):
    """Each second tier's points in cup matches against its top flight, minus forecasts made before each match week.

    `pairs` maps a second tier to its top flight. The deviation holds match luck and what the model didn't know that week."""
    membership, weeks, ordering = members(rows), defaultdict(list), Ordering()
    for i, (f, *_) in enumerate(rows):
        for low, high in pairs.items():
            if f.competition in CROSS_TIER and {f.home_division, f.away_division} == {low, high}:
                weeks[low, f.season, (f.day - date(f.season, 7, 1)).days // 7].append(i)
    found = {low: dict(matches=0, points=0., forecast=0., variance=0.) for low in pairs}
    for (low, year, week), ids in sorted(weeks.items()):
        before = date(year, 7, 1) + timedelta(7 * week)
        known = {k: v for k, v in membership.items() if k[0] <= year}
        net = Europe([r for r in rows if r[0].day < before], [rows[i][0] for i in ids], known, year, tiers, spreads, countries)
        state, _, _, factor = factorized_conditional(net, x, ordering=ordering)
        n, h = len(ids), net.settings(x)
        design = sparse.vstack([net.design[net.count:], net.threshold_design[net.count:]]).tocsr()
        spread = factor.projected_covariance(design)
        spread = (spread + spread.T) / 2 + 1e-9 * np.eye(2 * n)
        drawn = rng.multivariate_normal(design @ state, spread, draws, method='cholesky')
        gap, line = drawn[:, :n] + h[9] * np.exp(h[8]) * rng.standard_normal((draws, n)), np.maximum(drawn[:, n:], 1e-6)
        home, away, u = expit(gap - line), expit(-gap - line), rng.random((draws, n))
        at_home = np.array([rows[i][0].home_division == low for i in ids])
        points = lambda home_points: np.where(at_home, home_points, 1 - home_points).sum(-1)
        total = points(.5 + .5 * (u < home) - .5 * (u > 1 - away))
        row = found[low]
        row['matches'] += n
        row['points'] += float(points(.5 + .5 * np.sign([rows[i][1] for i in ids])))
        row['forecast'] += float(points(.5 + .5 * (home - away)).mean())
        row['variance'] += float(total.var())
    return {low: row | dict(z=(row['points'] - row['forecast']) / np.sqrt(row['variance']) if row['matches'] else None) for low, row in found.items()}
