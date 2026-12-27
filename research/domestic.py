"""Experimental July forecasts. The registered ranking engine does not import this module."""

from collections import defaultdict
from datetime import date

import numpy as np
from scipy import sparse
from scipy.linalg import cholesky, solve_triangular
from scipy.optimize import minimize
from scipy.sparse.linalg import splu
from scipy.special import expit, log_expit

from model.strength import Network, PRIOR_LOCATION, PRIOR_SCALE, centered_gradient


C = 'margin+tierspread+tierrho'
N = C + '+returns+allshots+style+drift'
VERSIONS = {'base': 'base', 'C': C, 'curve': C + '+curve', 'N': N, 'clue': N + '+clue'}
STEPS = (('step', 2), ('step', 3))
SHOT_PRIORS = [(np.log(.5), .5), (np.log(.7), .4), (.4, .5), (np.log(.15), .5), (np.log(.1), .5)]


def league(f):
    return f.competition == f.home_division == f.away_division


def july_elo(train, membership, tiers):
    """Center each July snapshot on the returning members of the destination division."""
    ratings, snapshots = {}, {}
    rosters = defaultdict(lambda: defaultdict(list))
    matches = defaultdict(list)
    for (year, club), div in sorted(membership.items()):
        rosters[year][div].append(club)
    for f, margin, _ in train:
        if league(f):
            matches[f.season].append((f, margin))
    for year, divisions in rosters.items():
        for div, clubs in divisions.items():
            known = [c for c in clubs if c in ratings]
            mean = np.mean([ratings[c] for c in known]) if known else 1500 - 150 * (tiers[div] - 1)
            for c in known:
                snapshots[year, c] = (ratings[c] - mean) / 174
            for c in clubs:
                ratings.setdefault(c, mean - (40 if known else 0))
        for f, margin in sorted(matches[year], key=lambda pair: pair[0].day):
            expected = expit((ratings[f.home] - ratings[f.away] + 65) / 174)
            result = 1 if margin > 0 else .5 if margin == 0 else 0
            change = 15 * np.log1p(max(1, abs(margin))) / np.log(2) * (result - expected)
            ratings[f.home] += change
            ratings[f.away] -= change
    return snapshots


def curve_values(train):
    table = defaultdict(lambda: defaultdict(list))
    for f, margin, _ in train:
        if league(f):
            share = 1 if margin > 0 else .5 if margin == 0 else 0
            table[f.season, f.competition][f.home].append(share)
            table[f.season, f.competition][f.away].append(1 - share)
    values = {}
    for (year, _), scores in table.items():
        clubs = sorted(scores, key=lambda c: (-np.mean(scores[c]), c))
        x = np.array([np.mean(scores[c]) for c in clubs])
        z = (x - x.mean()) / x.std() if x.std() else np.zeros_like(x)
        for c, v in zip(clubs, z**2 - (z**2).mean(), strict=True):
            values[year, c] = v
    return values


def matrix(entries, shape):
    if not entries:
        return sparse.csr_matrix(shape)
    i, j, v = zip(*entries)
    return sparse.csr_matrix((v, (i, j)), shape=shape)


class Domestic(Network):
    """Use the original model's fixture effects and replace the annual club transitions."""

    def __init__(self, train, targets, membership, year, tiers, version):
        self.version = version
        self.tiers = tiers
        self.shots = version in ('N', 'clue')
        self.location = list(PRIOR_LOCATION)
        self.width = list(PRIOR_SCALE)
        self.count = len(train)
        super().__init__([f for f, _, _ in train] + list(targets), membership, year)
        self.elo = july_elo(train, membership, tiers) if version == 'clue' else {}
        self.curve = curve_values(train) if version == 'curve' else {}
        if version != 'base':
            self.location.extend([0., 0.])
            self.width.extend([.25, .6])
            if version == 'curve':
                self.add([('carry', 'top'), ('carry', 'second')])
            self.add(STEPS)
        self.observed = np.array([s if self.shots and s is not None else np.nan for _, _, s in train])
        extra, drift = [], []
        if self.shots:
            for location, width in SHOT_PRIORS:
                self.location.append(location)
                self.width.append(width)
            self.add([('drift', *k) for k in self.club_seasons if k in membership])
            if version == 'clue':
                self.add([('clue',)])
            seen = [(i, train[i][0]) for i in np.flatnonzero(np.isfinite(self.observed))]
            self.add([('shot', c) for c in sorted({f.home.split(':')[0] for _, f in seen})])
            styles = {(f.season, c) for _, f in seen for c in (f.home, f.away)}
            self.add([('style', *k) for k in sorted(styles)])
            for i, f in seen:
                extra.append((i, self.index['shot', f.home.split(':')[0]], 1.))
                extra.extend((i, self.index['style', f.season, c], w) for c, w in ((f.home, 1.), (f.away, -1.)))
            for i, f in enumerate(self.fixtures):
                if f.day.year > f.season:
                    drift.extend((i, self.index['drift', f.season, c], w)
                                 for c, w in ((f.home, 1.), (f.away, -1.)) if (f.season, c) in membership)
        shape = len(self.fixtures), len(self.index)
        self.design.resize(shape)
        self.threshold_design.resize(shape)
        self.design = self.design + matrix(drift, shape)
        self.extra = matrix(extra, (self.count, len(self.index)))
        self.positive = [*self.thresholds, *(self.index[k] for k in STEPS if k in self.index)]
        cap = 1 if version == 'base' else 3
        self.y = np.clip([g for _, g, _ in train], -cap, cap)
        self.forms = margin_forms(self, cap)

    def add(self, keys):
        for key in keys:
            self.index[key] = len(self.index)

    def settings(self, x):
        return np.array(self.location) + np.array(self.width) * x

    def prior(self, x, shifts=None):
        a, mean, scale = super().prior(x[:5], shifts)
        if self.version == 'base':
            return a, mean, scale
        h = self.settings(x)
        for k in STEPS:
            mean[self.index[k]], scale[self.index[k]] = 1.1, .3
        if self.version == 'curve':
            for group in ('top', 'second'):
                scale[self.index['carry', group]] = .1
        if self.shots:
            sd = {'shot': .3, 'style': np.exp(h[10]), 'drift': np.exp(h[11]), 'clue': .3}
            for k, i in self.index.items():
                if k[0] in sd:
                    scale[i] = sd[k[0]]
        # Replace the club rows only. Outside clubs keep the registered boundary rule.
        keep = np.ones(len(self.index))
        rows, last = [], {}
        for s, c in self.club_seasons:
            d = self.membership.get((s, c))
            if not d:
                continue
            lower = self.tiers[d] > 1
            rho = expit(h[1] + (h[6] if lower else 0))
            spread = np.exp(h[0]) * (np.exp(h[5]) if lower else 1)
            i = self.index['club', s, c]
            keep[i] = 0
            rows.extend([(i, i, 1.), (i, self.index['division', s, d], -1.)])
            prev = last.get(c)
            last[c] = s
            continuing = prev == s - 1
            back = rho ** (s - prev) if continuing or (self.shots and prev is not None) else 0.
            if back:
                rows.extend([(i, self.index['club', prev, c], -back), (i, self.index['division', prev, d], back)])
                if self.shots:
                    rows.append((i, self.index['drift', prev, c], -back))
            if not continuing and s > self.first_season:
                rows.append((i, self.index['entrant',], back - 1))
            if self.version == 'curve' and self.membership.get((s - 1, c)) == d:
                rows.append((i, self.index['carry', 'second' if lower else 'top'], -self.curve[s - 1, c]))
            if (s, c) in self.elo:
                rows.append((i, self.index['clue',], -self.elo[s, c]))
            scale[i] = spread * np.sqrt(1 - back**2)
        return sparse.diags(keep) @ a + matrix(rows, a.shape), mean, scale


def margin_forms(net, cap):
    """Factor the difference of two logistic CDFs without subtracting nearly equal values."""
    y = net.y
    gap, threshold = net.design[:len(y)], net.threshold_design[:len(y)]
    size = abs(y)
    interior = size < cap
    low, high = threshold, threshold
    for step in range(2, cap + 1):
        j = net.index['step', step]
        low = low + matrix([(i, j, 1.) for i in np.flatnonzero(size >= step)], gap.shape)
        high = high + matrix([(i, j, 1.) for i in np.flatnonzero(size >= step - 1)], gap.shape)
    sign = np.where(y == 0, 1., np.sign(y))
    direction = sparse.diags(sign)
    u = direction @ gap + sparse.diags(np.where(y == 0, 1., -1.)) @ low
    v = (high - direction @ gap)[interior]
    width = (u[interior] + v).tocsr()
    return u, v, width, interior, direction


def likelihood(net, x):
    u, v, width, interior, direction = net.forms
    a, mean, scale = net.prior(x)
    q = a.multiply((1 / scale)[:, None]).tocsr()
    target = mean / scale
    offset = np.zeros(net.count)
    normalizer = np.log(scale).sum()
    if net.shots:
        h = net.settings(x)
        b, sigma, d = np.exp(h[7]), np.exp(h[8]), h[9]
        seen = np.isfinite(net.observed)
        observed = b * net.design[:net.count].multiply(seen[:, None]) + net.extra
        q = sparse.vstack([q, observed.tocsr()[seen] / sigma], format='csr')
        target = np.concatenate([target, net.observed[seen] / sigma])
        normalizer += seen.sum() * np.log(sigma)
        # Integrate missing shot noise approximately in training, by simulation in forecasts.
        shrink = np.where(seen, 1., 1 / np.sqrt(1 + 768 / (225 * np.pi**2) * (d * sigma)**2))
        move = d * (direction @ observed)
        u = sparse.diags(shrink) @ u - move
        v = sparse.diags(shrink[interior]) @ v + move[interior]
        width = sparse.diags(shrink[interior]) @ width
        offset = direction @ (d * np.where(seen, net.observed, 0.))
    return u, v, width, offset, -offset[interior], q, target, normalizer


def conditional(net, x, start=None):
    u, v, w, left, right, q, target, normalizer = likelihood(net, x)
    precision = q.T @ q
    center = q.T @ target
    if start is None:
        z = np.zeros(len(net.index))
        z[net.positive] = net.prior(x)[1][net.positive]
    else:
        z = start.copy()

    def objective(state):
        if np.min(state[net.positive]) <= 0:
            return -np.inf
        error = q @ state - target
        return (log_expit(u @ state + left).sum() + log_expit(v @ state + right).sum()
                + np.log(-np.expm1(-(w @ state))).sum() - .5 * error @ error)

    current = objective(z)
    for _ in range(60):
        p, r = expit(-(u @ z + left)), expit(-(v @ z + right))
        e = 1 / np.expm1(w @ z)
        grad = u.T @ p + v.T @ r + w.T @ e - precision @ z + center
        hessian = precision
        for design, weight in ((u, p * (1-p)), (v, r * (1-r)), (w, e * (1+e))):
            hessian = hessian + design.T @ design.multiply(weight[:, None])
        try:
            factor = splu(hessian.tocsc(), permc_spec='MMD_AT_PLUS_A', diag_pivot_thresh=0)
        except RuntimeError as error:  # SciPy's report of an exactly singular matrix
            raise ArithmeticError(str(error)) from error
        diagonal = factor.U.diagonal()
        if not np.all(diagonal > 0) or not np.array_equal(factor.perm_r, factor.perm_c):
            raise ArithmeticError('Invalid precision factor')
        step = factor.solve(grad)
        if grad @ step < 1e-8:
            return z, hessian, current - normalizer - .5 * np.log(diagonal).sum()
        for power in range(21):
            trial = z + (2. ** -power) * step
            value = objective(trial)
            if value >= current:
                z, current = trial, value
                break
        else:
            raise ArithmeticError('Conditional fit could not improve')
    raise ArithmeticError('Conditional fit did not converge')


def fit(net):
    start = None

    def cost(x):
        nonlocal start
        start, _, value = conditional(net, x, start)
        return .5 * x @ x - value

    def gradient(x):
        return centered_gradient(cost, x, step=.05)

    x = np.zeros(len(net.location))
    for _ in range(4):
        result = minimize(cost, x, jac=gradient, method='BFGS', options={'gtol': .2, 'maxiter': 18})
        x = result.x
        slope = float(abs(result.jac).max())
        if np.isfinite(result.fun) and slope <= .5:
            state, precision, _ = conditional(net, x, start)
            return state, cholesky(precision.toarray(), lower=True), x, slope
    raise ArithmeticError(f'Fit failed the gradient check: {slope}')


def forecast(train, targets, tiers, year, version):
    """Train on (Fixture, capped home margin, log shot ratio or None); predict league fixtures."""
    if version not in VERSIONS or not train or not targets:
        raise ValueError('Expected a supported version, training matches and targets')
    cut = date(year, 7, 1)
    membership, keys = {}, set()
    for f, g, s in train:
        if f.season >= year or f.day >= cut or int(g) != g or abs(g) > 3:
            raise ValueError('Invalid training date or margin')
        if s is not None and (not league(f) or not np.isfinite(s)):
            raise ValueError('Invalid shot observation')
    for f in targets:
        if f.season != year or not cut <= f.day < date(year + 1, 7, 1) or not league(f):
            raise ValueError('Invalid target')
    for f in [f for f, _, _ in train] + list(targets):
        if not f.home or not f.away or f.home == f.away or f.key in keys:
            raise ValueError('Invalid or repeated fixture')
        keys.add(f.key)
        for c, d in ((f.home, f.home_division), (f.away, f.away_division)):
            if d and (d not in tiers or membership.setdefault((f.season, c), d) != d):
                raise ValueError('Unknown or conflicting division')
    net = Domestic(train, targets, membership, year, tiers, version)
    mean, factor, x, slope = fit(net)
    rng = np.random.default_rng([2026122701, year, len(VERSIONS[version])])
    states = mean[:, None] + solve_triangular(factor.T, rng.standard_normal((len(mean), 2000)))
    gap = net.design[len(train):] @ states
    h = net.settings(x)
    if net.shots:
        gap += h[9] * np.exp(h[8]) * rng.standard_normal(gap.shape)
    threshold = states[net.threshold_index[len(train):]]
    if (threshold <= 0).any():
        raise ArithmeticError('Nonpositive draw threshold')
    home, away = expit(gap - threshold), expit(-gap - threshold)
    p = np.column_stack([home.mean(1), 1 - home.mean(1) - away.mean(1), away.mean(1)])
    if not np.all(p > 0) or not np.allclose(p.sum(1), 1.):
        raise ArithmeticError('Invalid probabilities')
    points = defaultdict(list)
    for f, share in zip(targets, (home + .5 * (1 - home - away)).mean(1), strict=True):
        points[f.home].append(share)
        points[f.away].append(1 - share)
    third = {}
    for div in {f.competition for f in targets}:
        clubs = sorted(net.rosters[div], key=lambda c: (-np.mean(points[c]), c))
        n = len(clubs) // 3
        for i, c in enumerate(clubs):
            third[c] = 'top' if i < n else 'bottom' if i >= len(clubs) - n else 'middle'
    return p, third, h, slope
