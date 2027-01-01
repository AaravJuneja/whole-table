# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Placing the leagues with the newer model, and the checks each division must pass first. EXPERIMENTS.md holds the limits.

  python -m research.placing plan <seed>
  python -m research.placing try <seed> <season> <first world> <stop before>
  python -m research.placing tried <seed> <season>
  python -m research.placing run <seed> <season>

`plan` saves the plan and prints its hash, binding the code, input, solver versions and seed. `try` runs the comparison on
invented results for a later season's schedule, and `tried` judges them. `run` refuses until EXPERIMENTS.md holds the plan's hash
and those have passed, then fits the real season's comparison and its checks once and saves whatever comes of it.

The input holds every match from 2020/21 with its capped margin and shot ratio, and the starting settings with their uncertainty.
A strength here is a division's average club minus the average of the other divisions, in Elo points.
"""

from collections import defaultdict
from datetime import date, timedelta
import fcntl
from hashlib import sha256
import json
from os import environ
import sys

import numpy as np
from scipy import sparse
from scipy.special import expit, log_expit

from model.inputs import CROSS_TIER, Fixture
from .europe import Europe
from .fast_forecasts import Ordering, factorized_conditional
from .fresh import ROOT, published, write
from .known import ELO, compare, figures, invent, members, own, places, roster_figures, verdict
from .worlds import CLOSE, EFFECT, LEVEL, OURS, commit, held, ratio, token, versions

threads = environ.get('OPENBLAS_NUM_THREADS', '')
from model.placement import cut_ledger  # asks for three threads, for the older model's fits
environ['OPENBLAS_NUM_THREADS'] = threads


INPUT = ROOT / '.pilot-local' / 'placing' / 'matches.json'
HOME = ROOT / '.pilot-local' / 'placing'
PAIRS = {'E1': 'E0', 'SP2': 'SP1'}  # second tiers and their top flights
YEARS = 5
SEASONS = 2024, 2025, 2026
LATER = 2025, 2026  # their schedules differ from the simulations'
POINTS = 64
DRAWS = POINTS * 312  # at each UEFA effect
TRIES = 60  # invented seasons for each later schedule, the fewest that can show wrong claims are below 5%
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

    Hamiltonian Monte Carlo around the normal approximation: it follows the normal part exactly and corrects for the rest.
    A path is a quarter turn, so where the approximation is good one accepted move nearly forgets the start."""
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

    e, found, taken = np.zeros(len(center)), [], 0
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


def exact(rows, ours, tiers, x, cover, spreads, rng, points=400, draws=10, effect=None):
    """The comparison without the normal approximation: `points` settings chosen afresh, and exact draws at each one.

    Returns draws of the shares by setting, and the share of moves accepted at each. Setting i and i + points / 2 are opposites."""
    year = max(f.season for f, *_ in rows)
    net = Europe(rows, [], members(rows), year, tiers, spreads, effect=effect)
    design, sizes = places(net, ours)
    design, ordering = sparse.csr_matrix(design), Ordering()
    half = rng.standard_normal((points // 2, len(x))) @ np.linalg.cholesky(cover).T
    start, found, accepted = None, [], []
    for point in x + np.concatenate([half, -half]):
        drawn, taken, center = sample(net, point, design, rng, draws, start=start, ordering=ordering)
        start = center if start is None else start
        found.append(roster_figures(drawn[:, :-2], drawn[:, -2], drawn[:, -1], sizes))
        accepted.append(taken)
    return np.array(found), np.array(accepted)


def second_tiers(rows, pairs, tiers, x, spreads, rng, draws=4000):
    """Each second tier's points in cup matches against its top flight, minus forecasts from the matches before each match week.

    The settings and spreads given are the season's own, so they have seen every match. Only the clubs' strengths start afresh each week.

    `pairs` maps a second tier to its top flight. The deviation holds match luck and what the model didn't know that week."""
    membership, weeks, ordering = members(rows), defaultdict(list), Ordering()
    for i, (f, *_) in enumerate(rows):
        for low, high in pairs.items():
            if f.competition in CROSS_TIER and {f.home_division, f.away_division} == {low, high}:
                weeks[low, f.season, (f.day - date(f.season, 7, 1)).days // 7].append(i)
    found = {low: dict(matches=0, points=0., forecast=0., variance=0.) for low in pairs}
    for (low, year, week), ids in sorted(weeks.items()):
        before = date(year, 7, 1) + timedelta(7 * week)
        net = Europe([r for r in rows if r[0].day < before], [rows[i][0] for i in ids], membership, year, tiers, spreads)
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
    return dict(share=100 * samples[0].mean(0), range=100 * found['share'], gap=100 * found['gap'], ahead=found['ahead'],
                places=np.stack([np.min([e[0] for e in ends], 0), np.max([e[1] for e in ends], 0)]))


def differences(usual, exact):
    """The largest differences between the comparison and the exact draws, division by division."""
    claims = (usual['ahead'] >= CLAIM) != (exact['ahead'] >= CLAIM)
    return dict(share=abs(usual['share'] - exact['share']), ends=abs(usual['range'] - exact['range']).max(0),
                gaps=abs(usual['gap'] - exact['gap']).max((0, 1)),
                places=abs(usual['places'] - exact['places']).max(0), claims=(claims & (abs(exact['ahead'] - CLAIM) > .02)).any(1))


def precision(samples, rng, repeats=200):
    """The simulation error of what draws would publish, from drawing whole pairs of opposite settings again.

    Each UEFA effect has its own draws, by setting and in the order of `exact`."""
    found = []
    for _ in range(repeats):
        again = []
        for s in samples:
            half = len(s) // 2
            picked = rng.integers(half, size=half)
            again.append(s[np.concatenate([picked, picked + half])].reshape(-1, s.shape[-1]))
        found.append(summary(*again))
    return {k: np.std([f[k] for f in found], 0) for k in found[0]}


def limits(result, *, separate_sampler=False, ours=None):
    """Every published limit for each division."""
    accepted = np.array(result['accepted'])
    settings_axis = 1 if separate_sampler else None
    sampler = np.all((accepted.mean(axis=settings_axis) >= .8) & ((accepted < .3).mean(axis=settings_axis) <= .01))
    found = {}
    for i, division in enumerate(OURS if ours is None else ours):
        alone = next(c['direct_after_cut'][division]['matches'] for c in result['ledger']['cuts'].values()
                     if c['label'].startswith(f'{division} most linked'))
        moves = [(abs(move[i]), move[i]**2 / max(more[i], 1e-9)) for move, more in result['removed'].values()]
        apart, tier = result['differences'], result['second_tiers'].get(division)
        found[division] = dict(start=max(abs(v) for (d, _), v in result['starting'].items() if d == division) <= 25,
                               direct=alone > 0,
                               evidence=not any(size > 15 and ratio > 3.25**2 for size, ratio in moves),
                               sampler=sampler,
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
    return rows, defaultdict(lambda: 1, given['tiers']), *(np.array(given[k]) for k in ('settings', 'cover')), {tuple(k.split('|')): v for k, v in given['centers'].items()}


def comparison(rows, tiers, cover, rng, *, ours=None):
    """The comparison to publish: draws of the shares by setting at both UEFA effects, the settings and the spreads.

    The search for the settings starts from the prior's centre."""
    ours = OURS if ours is None else ours
    first, second = rng.spawn(2)
    options = dict(draws=DRAWS, points=POINTS, cover=cover, fast=True)
    one, _, x, spreads = figures(rows, ours, tiers, first, start=np.zeros(len(cover)), **options)
    two = compare(rows, ours, tiers, x, second, spreads=spreads, effect=EFFECT / ELO, **options)[0]
    if not (np.isfinite(one).all() and np.isfinite(two).all()):
        raise ArithmeticError('Non-finite draws')
    return [s.reshape(POINTS, -1, len(ours)) for s in (one, two)], x, spreads


def flat(samples):
    return [s.reshape(-1, s.shape[-1]) for s in samples]


def run(rows, tiers, cover, seed, year, *, separate_sampler=False, ours=None):
    """One season's comparison and all its checks."""
    ours = OURS if ours is None else ours
    fitting, sampling, cups, errors = (np.random.default_rng(s) for s in np.random.SeedSequence([seed, year]).spawn(4))
    found, x, spreads = comparison(rows, tiers, cover, fitting, ours=ours)
    membership = members(rows)
    build = lambda kept: Shifted(kept, [], membership, year, tiers, spreads)
    full = estimate(build(rows), ours, x)
    ledger, cut = removed(build, rows, ours, x, full)
    exactly, accepted = zip(*(exact(rows, ours, tiers, x, cover, spreads, sampling, effect=e) for e in (None, EFFECT / ELO)))
    usual, true = summary(*flat(found)), summary(*flat(exactly))
    result = dict(season=year, settings=x, spreads=spreads, strength=full, usual=usual, exact=true, differences=differences(usual, true),
                  luck=dict(usual=precision(found, errors), exact=precision(exactly, errors)), accepted=accepted,
                  starting=starting(build, rows, ours, x, full), ledger=ledger, removed=cut,
                  second_tiers=second_tiers(rows, PAIRS, tiers, x, spreads, cups))
    result['limits'] = limits(result, separate_sampler=separate_sampler, ours=ours)
    result['checks_passed'] = all(all(row.values()) for row in result['limits'].values())
    return result


def plain(value):
    """The same value with only what JSON can hold."""
    if isinstance(value, dict):
        return {'|'.join(map(str, k)) if isinstance(k, tuple) else str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value.tolist() if isinstance(value, (np.ndarray, np.generic)) else value


def attempt(rows, tiers, real, cover, centers, seed, year, number, *, ours=None):
    """The comparison on invented results for this season's schedule, with everything the limits in `tried` need."""
    ours = OURS if ours is None else ours
    truth, fitting = (np.random.default_rng(s) for s in np.random.SeedSequence([seed, year, 1 + number]).spawn(2))
    x = real + np.linalg.cholesky(cover) @ truth.standard_normal(len(real))
    blank = [(f, 0, None if shot is None else 0.) for f, _, shot in rows]
    results, share, means = invent(blank, ours, tiers, x, {}, truth, None, centers, LEVEL)
    found = verdict(*flat(comparison(results, tiers, cover, fitting, ours=ours)[0]))
    return dict(share=share, means=means, range=found['share'], gap=found['gap'], ahead=found['ahead'])


def tried(found, *, count_failed_divisions=False, ours=None):
    """The published limits for the invented seasons of one schedule."""
    ours = OURS if ours is None else ours
    lost = [f['error'] for f in found if 'error' in f]
    good = [{k: np.array(v) for k, v in f.items()} for f in found if 'error' not in f]
    if len(found) != TRIES:
        return dict(seasons=len(found), lost=lost, passed=False)
    if not good:
        failure = dict(seasons=len(found), lost=lost, passed=False)
        if count_failed_divisions:
            failure.update(coverage=0., coverage_bound=0., divisions=dict.fromkeys(ours, 0.))
        return failure
    gaps = [f['share'][:, None] - f['share'] for f in good]
    inside = np.array([(f['range'][0] <= f['share']) & (f['share'] <= f['range'][1]) for f in good])
    pairs = np.array([(f['gap'][0] <= g) & (g <= f['gap'][1]) for f, g in zip(good, gaps)])
    each = np.concatenate([inside.mean(1), np.zeros(len(lost))])
    near = [abs(f['means'][:, None] - f['means']) < CLOSE for f in good]
    wrong = [((f['ahead'] >= CLAIM) & (g <= 0) & n).sum() for f, g, n in zip(good, gaps, near)]
    rate, top = ratio(wrong, [(n.sum() - len(n)) / 2 for n in near])
    bound = each.mean() - 1.645 * each.std(ddof=1) / len(each)**.5
    division_coverage = inside.sum(0) / len(found) if count_failed_divisions else inside.mean(0)
    pair_coverage = pairs.mean(0)
    result = dict(seasons=len(found), lost=lost, coverage=each.mean(), coverage_bound=bound,
                  divisions=dict(zip(ours, division_coverage, strict=True)), lowest_pair=pair_coverage.min(),
                  wrong=int(sum(wrong)), wrong_rate=rate, wrong_bound=top, passed=bool(bound >= .85 and top <= .05 and not lost))
    if ours != OURS:
        first, second = np.triu_indices(len(ours), k=1)
        coverage = np.minimum(pair_coverage[first, second], pair_coverage[second, first])
        lowest = coverage.min()
        result['lowest_pairs'] = [(ours[i], ours[j]) for i, j, value in zip(first, second, coverage, strict=True)
                                  if value == lowest]
    return result


def save(path, made, work):
    """Do the work once, whatever comes of it. A numerical error is saved as the result."""
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if path.exists():
            raise ValueError(f'{path.stem} has already run')
        try:
            result = plain(work())
        except (ArithmeticError, np.linalg.LinAlgError) as error:
            result = dict(error=str(error), checks_passed=False)
        write(path, result | dict(made=made))
        return result


def main():
    step, seed, *rest = sys.argv[1:]
    made = dict(commit=commit(), input=sha256(INPUT.read_bytes()).hexdigest(), seed=int(seed), versions=versions())
    folder = HOME / token(made)[:12]
    if step == 'plan':
        with held(folder):
            if not (folder / 'plan.json').exists():
                write(folder / 'plan.json', made)
        print(json.dumps(made), token(made))
        return
    year = int(rest[0])
    if year not in SEASONS:
        raise ValueError('Not a season in the rule')
    rows, tiers, real, cover, centers = read(made['input'], year)
    tries = lambda: tried([json.loads(p.read_text()) for n in range(TRIES) if (p := folder / f'{year}-{n}.json').exists()])
    if step == 'try':
        for number in range(*map(int, rest[1:])):
            save(folder / f'{year}-{number}.json', made, lambda: attempt(rows, tiers, real, cover, centers, made['seed'], year, number))
            print(year, number, flush=True)
    elif step == 'tried':
        print(json.dumps(plain(tries()), indent=1))
    elif step == 'run':
        published(token(made))
        if year in LATER and not tries()['passed']:
            raise ValueError('The invented seasons on this schedule have not passed')
        result = save(folder / f'{year}.json', made, lambda: run(rows, tiers, cover, made['seed'], year))
        print(json.dumps({k: v for k, v in result.items() if k in ('limits', 'checks_passed', 'error')}, indent=1))
    else:
        raise ValueError('Expected plan, try, tried or run')


if __name__ == '__main__':
    main()
