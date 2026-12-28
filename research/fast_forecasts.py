"""Experimental sparse linear algebra for the domestic and European forecasts."""

from collections import defaultdict
from datetime import date

import numpy as np
from scipy import sparse
from scipy.linalg import solve_triangular
from scipy.sparse.linalg import splu, spsolve_triangular
from scipy.special import expit, log_expit

from .domestic import likelihood
from .europe import STEPS, STRENGTH, Europe
from .weekly import NODES, WEIGHTS


class Precision:
    """Factor a symmetric positive definite precision as P H P.T = L D L.T."""

    def __init__(self, hessian, ordering=None):
        hessian = hessian.tocsc()
        if ordering is None:
            self.factor = self._factor(hessian, 'MMD_AT_PLUS_A')
            self.order = np.argsort(self.factor.perm_c)
            self.inverse = None
        else:
            self.factor, self.order, self.inverse = ordering.factor(hessian)
        self.diagonal = self.factor.U.diagonal()
        if not np.all(np.isfinite(self.diagonal) & (self.diagonal > 0)):
            raise ArithmeticError('Invalid precision factor')

    @staticmethod
    def _factor(hessian, ordering):
        try:
            factor = splu(hessian, permc_spec=ordering, diag_pivot_thresh=0)
        except RuntimeError as error:
            raise ArithmeticError(str(error)) from error
        if not np.array_equal(factor.perm_r, factor.perm_c):
            raise ArithmeticError('Invalid precision factor')
        return factor

    def solve(self, rhs):
        if self.inverse is None:
            return self.factor.solve(rhs)
        return self.factor.solve(rhs[self.order])[self.inverse]

    def row_variances(self, design):
        """Return diag(design @ inv(H) @ design.T) with one forward solve per block."""
        if design.shape[1] != len(self.diagonal):
            raise ValueError('Design and precision have different numbers of columns')
        design = sparse.csc_matrix(design[:, self.order])
        variance = np.zeros(design.shape[0])
        if not design.nnz:
            return variance

        # L is lower triangular, so each marked column can only reach later rows.
        lower = self.factor.L
        reached = np.diff(design.indptr) != 0
        for i in range(len(reached)):
            if reached[i]:
                reached[lower.indices[lower.indptr[i]:lower.indptr[i+1]]] = True
        lower = lower[:, reached][reached, :]
        design = design[:, reached].tocsr()
        scale = np.sqrt(self.diagonal[reached])[:, None]
        # Cap the dense right-hand-side workspace at about 4 MiB.
        block = max(1, 2**19 // len(scale))
        for first in range(0, len(variance), block):
            last = min(first + block, len(variance))
            rhs = design[first:last].T.toarray(order='F')
            whitened = spsolve_triangular(lower, rhs, unit_diagonal=True, overwrite_b=True)
            whitened /= scale
            variance[first:last] = np.einsum('ij,ij->j', whitened, whitened)
        if not np.all(np.isfinite(variance)):
            raise ArithmeticError('Invalid gap variance')
        return variance

    def selected_inverse(self):
        return SelectedInverse(self)


def _positions(keys, requested):
    index = np.searchsorted(keys, requested)
    return np.where(keys[np.minimum(index, len(keys)-1)] == requested, index, len(keys))


class SelectedInverse:
    """Compute only inverse entries on the filled lower triangle of the precision."""

    def __init__(self, precision):
        self.precision = precision
        self.inverse_order = np.argsort(precision.order)
        diagonal, lower = precision.diagonal, precision.factor.L
        lower.sort_indices()
        rows, starts, entries = lower.indices, lower.indptr, lower.data
        n = len(diagonal)
        self.keys = np.repeat(np.arange(n, dtype=np.int64), np.diff(starts)) * n + rows
        self.values = np.full(len(rows) + 1, np.nan)
        end = n
        while end:
            start = end - 1
            # A supernode has identical support below its dense diagonal block.
            while start and np.array_equal(rows[starts[start-1]+1:starts[start]], rows[starts[start]:starts[start+1]]):
                start -= 1
            group = np.arange(start, end)
            tail = rows[starts[end-1]+1:starts[end]].astype(np.int64)
            tail_positions = starts[group+1] - len(tail) + np.arange(len(tail))[:, None]
            coupling = entries[tail_positions]
            if start == end - 1:
                direct = np.array([[1 / diagonal[start]]])
            else:
                local = lower[:, start:end][start:end, :].toarray()
                inv = solve_triangular(local, np.eye(len(group)), lower=True, unit_diagonal=True)
                coupling = coupling @ inv
                direct = (inv.T / diagonal[start:end]) @ inv
            row, col = np.tril_indices(len(tail))
            trailing = np.empty((len(tail), len(tail)))
            trailing[row, col] = trailing[col, row] = self.values[_positions(self.keys, tail[col]*n + tail[row])]
            # The block Takahashi recursion is the block inverse formula applied in reverse order.
            off_diagonal = -(trailing @ coupling)
            block = direct - coupling.T @ off_diagonal
            row, col = np.tril_indices(len(group))
            self.values[starts[group[col]] + row-col] = block[row, col]
            self.values[tail_positions] = off_diagonal
            end = start

    def row_variances(self, design):
        """Evaluate sparse rows, solving any that need entries outside the inverse subset."""
        design = sparse.csr_matrix(design)
        n = design.shape[1]
        if n != len(self.inverse_order):
            raise ValueError('Design and precision have different numbers of columns')
        variance = np.zeros(design.shape[0])
        missing = []
        for i in range(len(variance)):
            part = slice(design.indptr[i], design.indptr[i+1])
            indices = self.inverse_order[design.indices[part]].astype(np.int64)
            coefficients = design.data[part]
            # The inverse gather is quadratic in row width.
            if len(indices) > 32:
                missing.append(i)
                continue
            left, right = indices[:, None], indices[None, :]
            block = self.values[_positions(self.keys, np.minimum(left, right)*n + np.maximum(left, right))]
            variance[i] = coefficients @ block @ coefficients
            if not np.isfinite(variance[i]) or variance[i] < 0:
                missing.append(i)
        if missing:
            variance[missing] = self.precision.row_variances(design[missing])
        return variance


class Ordering:
    """Cache SuperLU's column order and CSC entry positions for one sparsity pattern."""

    def __init__(self):
        self.pattern = None

    def factor(self, hessian):
        hessian.sort_indices()
        if (self.pattern is not None and self.pattern[0] == hessian.shape
                and np.array_equal(self.pattern[1], hessian.indptr)
                and np.array_equal(self.pattern[2], hessian.indices)):
            permuted = sparse.csc_matrix((hessian.data[self.positions], self.indices, self.indptr), shape=hessian.shape)
            return Precision._factor(permuted, 'NATURAL'), self.order, self.inverse

        factor = Precision._factor(hessian, 'MMD_AT_PLUS_A')
        self.pattern = hessian.shape, hessian.indptr.copy(), hessian.indices.copy()
        self.inverse = factor.perm_c.copy()
        self.order = np.argsort(self.inverse)
        # Permute source entry numbers once so later factors can gather only values.
        positions = sparse.csc_matrix((np.arange(hessian.nnz), hessian.indices, hessian.indptr), shape=hessian.shape)
        positions = positions[self.order, :][:, self.order]
        positions.sort_indices()
        self.positions, self.indices, self.indptr = positions.data, positions.indices, positions.indptr
        return factor, self.order, None


def factorized_conditional(net, x, start=None, *, ordering=None):
    """Use the original Newton and line-search rules and return the final factor as well."""
    u, v, w, left, right, q, target, normalizer = likelihood(net, x)
    precision = q.T @ q
    center = q.T @ target
    if start is None:
        z = np.zeros(len(net.index))
        z[net.positive] = net.prior(x)[1][net.positive]
    else:
        z = start.copy()
    if not np.all(z[net.positive] > 0):
        raise ArithmeticError('Nonpositive threshold')
    if ordering is None:
        ordering = Ordering()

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
        factor = Precision(hessian, ordering)
        step = factor.solve(grad)
        if grad @ step < 1e-8:
            return z, hessian, current - normalizer - .5 * np.log(factor.diagonal).sum(), factor
        for power in range(21):
            trial = z + (2. ** -power) * step
            value = objective(trial)
            if value >= current:
                z, current = trial, value
                break
        else:
            raise ArithmeticError('Conditional fit could not improve')
    raise ArithmeticError('Conditional fit did not converge')


def conditional(net, x, start=None, *, ordering=None):
    return factorized_conditional(net, x, start, ordering=ordering)[:3]


def learn_spreads(rows, membership, year, tiers, x, countries=True):
    """Run the existing spread updates using one inverse subset per EM iteration."""
    train = [r for r in rows if r[0].season < year and r[0].day < date(year, 6, 10)]
    net = Europe(train, [], membership, year, tiers, countries=countries)
    ordering = Ordering()
    clubs, start = defaultdict(list), None
    for (season, club), division in net.membership.items():
        if season < year:
            clubs[division].append(net.index['club', season, club])
    for _ in range(STEPS):
        start, _, _, factor = factorized_conditional(net, x, start, ordering=ordering)
        a, mean, scale = net.prior(x)
        inverse, found = factor.selected_inverse(), {}
        for division, indices in clubs.items():
            part = a[indices]
            size = (part @ start - mean[indices])**2 + inverse.row_variances(part)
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
