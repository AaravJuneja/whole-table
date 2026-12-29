# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Placing the leagues with the newer model, and the checks each division must pass first. EXPERIMENTS.md holds the limits.

  python -m research.placing plan <seed>
  python -m research.placing run <seed> <season>

`plan` saves the plan and prints its hash, binding the code, input, solver versions and seed. `run` refuses until EXPERIMENTS.md
holds that hash, then fits one season's comparison and its checks and saves them once.

The input holds every match from 2020/21 with its capped margin and shot ratio, and the starting settings with their uncertainty.
A strength here is a division's average club minus the average of the other divisions, in Elo points.
"""

from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
import json
import sys

import numpy as np
from scipy import sparse
from scipy.special import expit, log_expit

from model.inputs import CROSS_TIER, Fixture
from model.placement import cut_ledger
from .europe import Europe
from .fast_forecasts import Ordering, factorized_conditional
from .fresh import ROOT, published, write
from .known import ELO, compare, figures, members, own, places, roster_figures, verdict
from .worlds import EFFECT, OURS, commit, held, token, versions


INPUT = ROOT / '.pilot-local' / 'placing' / 'matches.json'
HOME = ROOT / '.pilot-local' / 'placing'
PAIRS = {'E1': 'E0', 'SP2': 'SP1'}  # second tiers and their top flights
YEARS = 5
SHIFT = 200  # Elo points
CLAIM = .955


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


def summary(*samples):
    """What the comparison would publish from draws of the shares at each UEFA effect, in percentage points and places."""
    found, ranks = verdict(*samples), [(s[:, :, None] < s[:, None]).sum(2) + 1 for s in samples]
    ends = [np.quantile(r, (.05, .95), axis=0, method='nearest') for r in ranks]
    return dict(share=100 * samples[0].mean(0), range=100 * found['share'], ahead=found['ahead'],
                places=np.stack([np.min([e[0] for e in ends], 0), np.max([e[1] for e in ends], 0)]))


def differences(usual, exact):
    """The largest differences between the comparison and the exact draws, division by division."""
    claims = (usual['ahead'] >= CLAIM) != (exact['ahead'] >= CLAIM)
    return dict(share=abs(usual['share'] - exact['share']), ends=abs(usual['range'] - exact['range']).max(0),
                places=abs(usual['places'] - exact['places']).max(0), claims=(claims & (abs(exact['ahead'] - CLAIM) > .02)).any(1))


def limits(result):
    """Every published limit for each division."""
    found = {}
    for i, division in enumerate(OURS):
        direct = result['ledger']['divisions'][division]['direct']['matches']
        alone = next(c['direct_after_cut'][division]['matches'] for c in result['ledger']['cuts'].values()
                     if c['label'].startswith(f'{division} most linked'))
        moves = [(abs(move[i]), move[i]**2 / max(more[i], 1e-9)) for move, more in result['removed'].values()]
        apart, tier = result['differences'], result['second_tiers'].get(division)
        found[division] = dict(start=max(abs(v) for (d, _), v in result['starting'].items() if d == division) <= 25,
                               direct=direct > 0 and alone > 0,
                               evidence=not any(size > 15 and ratio > 3.25**2 for size, ratio in moves),
                               cups=tier is None or bool(tier['matches'] and abs(tier['z']) <= 2.24),
                               share=apart['share'][i] <= .75, ends=apart['ends'][i] <= 1.5, places=apart['places'][i] <= 1, claims=not apart['claims'][i])
    return {d: {k: bool(v) for k, v in row.items()} for d, row in found.items()}


def read(expected, year):
    body = INPUT.read_bytes()
    if sha256(body).hexdigest() != expected:
        raise RuntimeError('The input changed')
    given = json.loads(body)
    rows = [(Fixture(season, date.fromisoformat(day), *rest), margin, shot) for season, day, *rest, margin, shot in given['matches']
            if year - YEARS < season <= year]
    return rows, defaultdict(lambda: 1, given['tiers']), *(np.array(given[k]) for k in ('settings', 'curvature', 'cover'))


def run(rows, tiers, start, curvature, cover, seed, year):
    """One season's comparison and all its checks."""
    fitting, large, sampling, cups = (np.random.default_rng(s) for s in np.random.SeedSequence([seed, year]).spawn(4))
    effect, draws = EFFECT / ELO, 20000
    one, _, x, spreads = figures(rows, OURS, tiers, fitting, start=start, curvature=curvature, draws=draws, cover=cover, fast=True)
    two = compare(rows, OURS, tiers, x, large, draws=draws, spreads=spreads, effect=effect, cover=cover, fast=True)[0]
    membership = members(rows)
    build = lambda kept: Shifted(kept, [], membership, year, tiers, spreads)
    full = estimate(build(rows), OURS, x)
    ledger, cut = removed(build, rows, OURS, x, full)
    exactly = [exact(rows, OURS, tiers, x, cover, spreads, sampling, effect=e) for e in (None, effect)]
    usual, true = summary(one, two), summary(*(e.reshape(-1, len(OURS)) for e, _ in exactly))
    result = dict(season=year, settings=x, spreads=spreads, strength=full, usual=usual, exact=true, differences=differences(usual, true),
                  error=[100 * e.mean(1).std(0, ddof=1) / len(e)**.5 for e, _ in exactly], accepted=[a for _, a in exactly],
                  starting=starting(build, rows, OURS, x, full), ledger=ledger, removed=cut,
                  second_tiers=second_tiers(rows, PAIRS, tiers, x, spreads, cups))
    result['limits'] = limits(result)
    result['passed'] = all(all(row.values()) for row in result['limits'].values())
    return result


def plain(value):
    """The same value with only what JSON can hold."""
    if isinstance(value, dict):
        return {'|'.join(map(str, k)) if isinstance(k, tuple) else str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value.tolist() if isinstance(value, (np.ndarray, np.generic)) else value


def main():
    step, seed, *rest = sys.argv[1:]
    made = dict(commit=commit(), input=sha256(INPUT.read_bytes()).hexdigest(), seed=int(seed), versions=versions())
    digest = token(made)
    folder = HOME / digest[:12]
    if step == 'plan':
        with held(folder):
            if not (folder / 'plan.json').exists():
                write(folder / 'plan.json', made)
        print(json.dumps(made), digest)
        return
    published(digest)
    year = int(rest[0])
    if (folder / f'{year}.json').exists():
        raise ValueError(f'{year} has already run')
    result = plain(run(*read(made['input'], year), made['seed'], year)) | dict(made=made)
    write(folder / f'{year}.json', result)
    print(json.dumps({k: result[k] for k in ('season', 'limits', 'passed')}, indent=1))


if __name__ == '__main__':
    main()
