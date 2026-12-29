# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE
"""Experimental sparse linear algebra for the domestic and European forecasts."""

from collections import defaultdict
from contextlib import contextmanager
from datetime import date
import warnings

import numpy as np
from scipy import sparse
from scipy.special import expit, log_expit
from sksparse import cholmod

from .domestic import Domestic
from .europe import STEPS, STRENGTH, Europe
from .forecast_assembly import Assembly, same_pattern, signature
from .weekly import NODES, WEIGHTS


@contextmanager
def checked_factor():
    with warnings.catch_warnings():
        warnings.simplefilter('error', cholmod.CholmodWarning)
        try:
            yield
        except (cholmod.CholmodNotPositiveDefiniteError, cholmod.CholmodInvalidInputError, cholmod.CholmodWarning) as error:
            raise ArithmeticError('Invalid precision factor') from error


class Precision:
    """Own one numeric factor of P H P.T = L L.T."""

    def __init__(self, hessian, ordering=None, *, lower=False):
        if not lower:
            hessian = sparse.tril(hessian, format='csc').astype(float, copy=False)
            hessian.sum_duplicates()
        self._factor = None
        symbolic = (Ordering() if ordering is None else ordering).symbolic(hessian)
        with checked_factor():
            workspace = symbolic.copy()
        self._refactor(hessian, workspace)

    def _refactor(self, lower, factor=None):
        # Only the Newton loop refactors this workspace, on its unchanged pattern.
        factor = self._factor if factor is None else factor
        self._factor = None
        if not np.all(np.isfinite(lower.data)):
            raise ArithmeticError('Invalid precision factor')
        with checked_factor():
            factor.factorize(lower)
        self._factor = factor

    def _ready(self):
        if self._factor is None:
            raise ArithmeticError('Invalid precision factor')
        return self._factor

    def logdet(self):
        with checked_factor():
            value = self._ready().logdet()
        if not np.isfinite(value):
            raise ArithmeticError('Invalid precision factor')
        return value

    def solve(self, rhs):
        with checked_factor():
            return self._ready().solve(rhs)

    def _design(self, design):
        factor = self._ready()
        if design.shape[1] != factor.N:
            raise ValueError('Design and precision have different numbers of columns')
        return sparse.csr_matrix(design[:, factor.get_perm()])

    def _forward(self, design):
        rhs = design.T.toarray(order='F')
        with checked_factor():
            return self._ready().solve(rhs, system='L')

    def row_variances(self, design):
        """Return diag(design @ inv(H) @ design.T) with one forward solve per block."""
        design = self._design(design)
        variance = np.zeros(design.shape[0])
        if not design.nnz:
            return variance
        # Cap the dense right-hand-side workspace at about 4 MiB.
        block = max(1, 2**19 // design.shape[1])
        for first in range(0, len(variance), block):
            last = min(first + block, len(variance))
            whitened = self._forward(design[first:last])
            variance[first:last] = np.einsum('ij,ij->j', whitened, whitened)
        if not np.all(np.isfinite(variance)):
            raise ArithmeticError('Invalid gap variance')
        return variance

    def projected_covariance(self, design):
        """Return the full covariance of the projected rows using the final factor."""
        design = self._design(design)
        if not design.nnz:
            return np.zeros((design.shape[0], design.shape[0]))
        whitened = self._forward(design)
        return whitened.T @ whitened


class Ordering:
    """Cache symbolic analysis and assembly for the current sparsity pattern.

    Use only one accelerator thread per process (CHOLMOD warning handling also
    requires this on Python 3.13), and keep cached network arrays and topology
    unchanged after first use. Settings and spread estimates may still vary.
    """

    def __init__(self):
        self.pattern = None
        self.assembly = None
        self.net = None

    def symbolic(self, lower):
        if self.pattern is None or not same_pattern(self.pattern, lower):
            with checked_factor():
                symbolic = cholmod.CholeskyFactor(lower, lower=True, order='amd', supernodal_mode='supernodal')
            self.pattern, self._symbolic = signature(lower), symbolic
        return self._symbolic

    def assembler(self, designs):
        for design in designs:
            design.sum_duplicates()
        if self.assembly is None or not self.assembly.matches(designs):
            self.assembly = Assembly(designs)
        return self.assembly

    def forms(self, net):
        if self.net is not net or self.likelihood.forms is not net.forms:
            self.likelihood, self.net = Likelihood(net), net
        return self.likelihood


class Likelihood:
    """Keep shot masks and row placement fixed across settings evaluations."""

    def __init__(self, net):
        self.net = net
        self.forms = net.forms
        self.prior = net.prior
        self.prepare_prior = type(net) in (Domestic, Europe) and net.version == 'clue'
        self.u, self.v, self.width, self.interior, direction = net.forms
        if net.shots:
            seen = np.isfinite(net.observed)
            self.shot_design = net.design[:net.count][seen]
            self.extra = net.extra[seen]
            self.observed = net.observed[seen]
            sign = direction.diagonal()
            self.sign = sign[seen]
            self.signed_shots = sign * np.where(seen, net.observed, 0.)
            self.seen = seen
            self.rows = np.r_[0, np.cumsum(seen)]

    def evaluate(self, x):
        net = self.net
        a, mean, scale = self.prior(x)
        if self.prepare_prior:
            self.prior = self.repeated_prior
            self.prepare_prior = False
        q = a.multiply((1 / scale)[:, None]).tocsr()
        target = mean / scale
        normalizer = np.log(scale).sum()
        u, v, width = self.u, self.v, self.width
        offset = np.zeros(net.count)
        if net.shots:
            h = net.settings(x)
            b, sigma, d = np.exp(h[7]), np.exp(h[8]), h[9]
            observed = b * self.shot_design + self.extra
            q = sparse.vstack([q, observed / sigma], format='csr')
            target = np.concatenate([target, self.observed / sigma])
            normalizer += len(self.observed) * np.log(sigma)
            shrink = np.where(self.seen, 1., 1 / np.sqrt(1 + 768 / (225 * np.pi**2) * (d * sigma)**2))
            signed = observed.multiply((d * self.sign)[:, None]).tocsr()
            move = sparse.csr_matrix((signed.data, signed.indices, signed.indptr[self.rows]), shape=u.shape)
            u = u.multiply(shrink[:, None]).tocsr() - move
            v = v.multiply(shrink[self.interior, None]).tocsr() + move[self.interior]
            width = width.multiply(shrink[self.interior, None]).tocsr()
            offset = d * self.signed_shots
        return u, v, width, offset, -offset[self.interior], q, target, normalizer, mean

    def repeated_prior(self, x):
        self.prior = RepeatedPrior(self.net).evaluate
        return self.prior(x)


class RepeatedPrior:
    """Reuse clue's zero-retention prior and fill the terms that depend on settings."""

    def __init__(self, net):
        self.net = net
        zero_retention = np.zeros(len(net.location))
        zero_retention[1] = -np.inf
        self.base, self.mean, self.scale = net.prior(zero_retention)
        self.groups = {name: np.array([i for key, i in net.index.items() if key[0] == name], dtype=int)
                       for name in ('europe', 'abroad', 'style', 'drift')}
        self.division_rows = [i for key, i in net.index.items() if key[0] == 'division' and key[1] > net.first_season]
        self.club_rows, self.inside, self.lower, self.gaps = [], [], [], []
        self.spread_rows = defaultdict(list)
        rows, columns, retention_rows, signs = [], [], [], []
        last_member, last_outside = {}, {}
        for season, club in net.club_seasons:
            key = season, club
            division = net.membership.get(key)
            i = net.index['club', *key]
            if key in net.membership:
                self.spread_rows[division].append(i)
            if division:
                previous = last_member.get(club)
                last_member[club] = season
                last_outside.pop(club, None)
                terms = []
                if previous is not None:
                    terms = [(('club', previous, club), -1), (('division', previous, division), 1),
                             (('drift', previous, club), -1)]
                    if previous != season - 1:
                        terms.append((('entrant',), 1))
            else:
                previous = last_outside.get(club)
                last_outside[club] = season
                terms = [] if previous is None else [(('outside',), 1), (('club', previous, club), -1)]
            for column, sign in terms:
                rows.append(i)
                columns.append(net.index[column])
                retention_rows.append(len(self.club_rows))
                signs.append(sign)
            self.club_rows.append(i)
            self.inside.append(bool(division))
            self.lower.append(bool(division and net.tiers[division] > 1))
            self.gaps.append(0 if previous is None else season - previous)
        self.inside = np.array(self.inside, dtype=bool)
        self.lower = np.array(self.lower, dtype=bool)
        self.gaps = np.array(self.gaps, dtype=int)
        self.transitions = self.gaps > 0
        # Align the variable coefficients to the union once, including zeros.
        n = len(net.index)
        entries = sparse.csr_matrix((np.ones(len(rows)), (rows, columns)), shape=(n, n))
        support = self.base.copy()
        support.data.fill(1.)
        pattern = support + entries
        pattern.sort_indices()
        keys = np.repeat(np.arange(n, dtype=np.int64), np.diff(pattern.indptr)) * n + pattern.indices
        self.positions = np.searchsorted(keys, np.asarray(rows, dtype=np.int64) * n + columns)
        fixed = self.base.tocoo()
        values = np.zeros(pattern.nnz)
        values[np.searchsorted(keys, fixed.row.astype(np.int64) * n + fixed.col)] = fixed.data
        self.base = sparse.csr_matrix((values, pattern.indices, pattern.indptr), shape=(n, n))
        self.retention_rows, self.signs = np.asarray(retention_rows, dtype=int), np.array(signs)

    def evaluate(self, x):
        net = self.net
        h = net.settings(x)
        scale = self.scale.copy()
        scale[self.division_rows] = np.exp(h[2])
        scale[self.groups['europe']] = np.exp(h[4])
        scale[self.groups['style']] = np.exp(h[10])
        scale[self.groups['drift']] = np.exp(h[11])
        if type(net) is Europe:
            scale[self.groups['abroad']] = np.exp(h[4]) if net.effect is None else net.effect

        rho = expit(h[1] + np.where(self.lower, h[6], 0.))
        retention = np.zeros(len(self.gaps))
        retention[self.transitions] = rho[self.transitions] ** self.gaps[self.transitions]
        spread = np.where(self.inside, np.exp(h[0]) * np.where(self.lower, np.exp(h[5]), 1.), np.exp(h[3]))
        scale[self.club_rows] = spread * np.sqrt(1 - retention**2)
        if type(net) is Europe and net.spreads:
            for division, rows in self.spread_rows.items():
                scale[rows] *= net.spreads.get(division, 1.)
        prior = self.base.copy()
        prior.data[self.positions] += self.signs * retention[self.retention_rows]
        return prior, self.mean, scale


def factorized_conditional(net, x, start=None, *, ordering=None):
    """Use the original Newton and line-search rules and return the final factor as well."""
    if not np.all(np.isfinite(x)):
        raise ArithmeticError('Invalid precision factor')
    if ordering is None:
        ordering = Ordering()
    u, v, w, left, right, q, target, normalizer, mean = ordering.forms(net).evaluate(x)
    if start is None:
        z = np.zeros(len(net.index))
        z[net.positive] = mean[net.positive]
    else:
        z = start.copy()
    if not np.all(z[net.positive] > 0):
        raise ArithmeticError('Nonpositive threshold')
    assembly = ordering.assembler((u, v, w, q))
    base = np.zeros(assembly.size)
    assembly.add(3, q.data, np.ones(q.shape[0]), base)
    ut, vt, wt, qt = u.T, v.T, w.T, q.T

    def objective(state):
        if np.min(state[net.positive]) <= 0:
            return -np.inf, None
        a, b, c = u @ state + left, v @ state + right, w @ state
        error = q @ state - target
        value = log_expit(a).sum() + log_expit(b).sum() + np.log(-np.expm1(-c)).sum() - .5 * error @ error
        return value, (a, b, c, error)

    current, terms = objective(z)
    factor = None
    for _ in range(60):
        a, b, c, error = terms
        p, r, e = expit(-a), expit(-b), 1 / np.expm1(c)
        grad = ut @ p + vt @ r + wt @ e - qt @ error
        values = base.copy()
        for i, (design, weight) in enumerate(((u, p * (1-p)), (v, r * (1-r)), (w, e * (1+e)))):
            assembly.add(i, design.data, weight, values)
        lower = assembly.matrix(values)
        if factor is None:
            factor = Precision(lower, ordering, lower=True)
        else:
            factor._refactor(lower)
        step = factor.solve(grad)
        if grad @ step < 1e-8:
            hessian = lower + sparse.tril(lower, -1).T
            return z, hessian, current - normalizer - .5 * factor.logdet(), factor
        for power in range(21):
            trial = z + (2. ** -power) * step
            value, new_terms = objective(trial)
            if value >= current:
                z, current, terms = trial, value, new_terms
                break
        else:
            raise ArithmeticError('Conditional fit could not improve')
    raise ArithmeticError('Conditional fit did not converge')


def conditional(net, x, start=None, *, ordering=None):
    return factorized_conditional(net, x, start, ordering=ordering)[:3]


def learn_spreads(rows, membership, year, tiers, x, countries=True):
    """Run the existing spread updates with forward solves for each division's variances."""
    train = [r for r in rows if r[0].season < year and r[0].day < date(year, 6, 10)]
    net = Europe(train, [], membership, year, tiers, countries=countries)
    ordering = Ordering()
    clubs, start = defaultdict(list), None
    for (season, club), division in net.membership.items():
        if season < year and ('club', season, club) in net.index:
            clubs[division].append(net.index['club', season, club])
    for _ in range(STEPS):
        start, _, _, factor = factorized_conditional(net, x, start, ordering=ordering)
        a, mean, scale = ordering.forms(net).prior(x)
        found = {}
        for division, indices in clubs.items():
            part = a[indices]
            size = (part @ start - mean[indices])**2 + factor.row_variances(part)
            size /= (scale[indices] / net.spreads.get(division, 1.))**2
            found[division] = float(np.sqrt((STRENGTH + size.sum()) / (STRENGTH + len(indices))))
        net.spreads = found
    return net.spreads


def probabilities(net, x):
    """Integrate the target gaps with the factor already computed by Newton."""
    state, _, _, factor = factorized_conditional(net, x)
    design = net.design[net.count:]
    variance = factor.row_variances(design)
    if net.shots:
        h = net.settings(x)
        variance += (h[9] * np.exp(h[8]))**2
    threshold = state[net.threshold_index[net.count:]][:, None]
    gap = (design @ state)[:, None] + np.sqrt(variance)[:, None] * NODES
    home, away = expit(gap - threshold) @ WEIGHTS, expit(-gap - threshold) @ WEIGHTS
    return np.column_stack([home, 1 - home - away, away])
