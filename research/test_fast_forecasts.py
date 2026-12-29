# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE
from ctypes import ArgumentError
import unittest
from unittest.mock import patch
import warnings

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from sksparse import cholmod

from research import domestic, europe, fast_forecasts, forecast_assembly, weekly
from research.europe import Europe
from research.known import members
from research.test_europe import TIERS, season


class PrecisionTests(unittest.TestCase):
    def test_variance_for_pairs_outside_the_factor_pattern(self):
        blocks = [sparse.csc_matrix(block) for block in ([[2., -1.], [-1., 2.]], [[4.]], [[5.]])]
        hessian = sparse.block_diag(blocks, format='csc')
        design = sparse.csr_matrix([[1., 0., -1., 0.], [2., -3., 0., 4.], [0., 0., 0., 0.]])
        expected = np.diag(design.toarray() @ np.linalg.solve(hessian.toarray(), design.T.toarray()))
        factor = fast_forecasts.Precision(hessian)
        np.testing.assert_allclose(factor.row_variances(design), expected, rtol=0, atol=1e-12)

    def test_variances_span_multiple_blocks(self):
        size, rows = 2000, 600
        precision = sparse.diags((-.5, np.linspace(2., 5., size), -.5), (-1, 0, 1), shape=(size, size), format='csc')
        i = np.arange(rows)
        design = sparse.csr_matrix((np.linspace(1., 2., rows), (i, 3 * i)), shape=(rows, size))
        solved = splu(precision).solve(design.T.toarray())
        expected = np.asarray(design.multiply(solved.T).sum(1)).ravel()
        np.testing.assert_allclose(fast_forecasts.Precision(precision).row_variances(design), expected, rtol=0, atol=1e-12)

    def test_cached_order_survives_changes_in_values_and_structure(self):
        ordering = fast_forecasts.Ordering()
        matrices = [sparse.diags(([1., 2.], [5., 6., 7.], [1., 2.]), (-1, 0, 1), format='csc'),
                    sparse.diags(([1., 3.], [6., 7., 8.], [1., 3.]), (-1, 0, 1), format='csc'),
                    sparse.eye(3, format='csc')]
        rhs = np.array([2., 5., -2.])
        with patch.object(cholmod, 'CholeskyFactor', wraps=cholmod.CholeskyFactor) as analyze:
            factors = [fast_forecasts.Precision(matrix, ordering) for matrix in matrices]
        self.assertEqual(analyze.call_count, 2)
        for matrix, factor in zip(matrices, factors, strict=True):
            dense = matrix.toarray()
            np.testing.assert_allclose(factor.solve(rhs), np.linalg.solve(dense, rhs), rtol=0, atol=1e-12)
            self.assertAlmostEqual(factor.logdet(), np.linalg.slogdet(dense).logabsdet)

    def test_sparse_precisions_against_dense_algebra(self):
        rng = np.random.default_rng(1229)
        reordered = False
        for size in (3, 8, 20, 40):
            ordering = fast_forecasts.Ordering()
            for _ in range(12):
                support = rng.random((size, size)) < .13
                design = sparse.csr_matrix(rng.normal(size=(7, size)) * (rng.random((7, size)) < .2))
                for _ in range(3):
                    source = rng.normal(size=support.shape) * support
                    dense = source.T @ source + np.eye(size) * .3
                    factor = fast_forecasts.Precision(sparse.csc_matrix(dense), ordering)
                    reordered |= not np.array_equal(factor._factor.get_perm(), np.arange(size))
                    rhs = rng.normal(size=size)
                    np.testing.assert_allclose(factor.solve(rhs), np.linalg.solve(dense, rhs), rtol=0, atol=1e-10)
                    self.assertAlmostEqual(factor.logdet(), np.linalg.slogdet(dense).logabsdet, delta=1e-10)
                    covariance = design @ np.linalg.solve(dense, design.T.toarray())
                    np.testing.assert_allclose(factor.projected_covariance(design), covariance, rtol=0, atol=1e-10)
                    np.testing.assert_allclose(factor.row_variances(design), covariance.diagonal(), rtol=0, atol=1e-10)
        self.assertTrue(reordered)

    def test_variance_when_elimination_cancels_an_entry(self):
        lower = sparse.csc_matrix([[1., 0., 0.], [.25, 1., 0.], [.25, 0., 1.]])
        hessian = lower @ lower.T
        # H[2, 1] is nonzero, but eliminating column 0 cancels L[2, 1] exactly.
        factor = fast_forecasts.Precision(hessian)
        result = factor.row_variances(sparse.eye(3, format='csr'))
        np.testing.assert_allclose(result, np.diag(np.linalg.inv(hessian.toarray())), rtol=0, atol=1e-12)

    def test_singular_and_indefinite_precision_raise(self):
        for matrix in ([[1., 1.], [1., 1.]], [[1., 2.], [2., 1.]], [[1., np.nan], [np.nan, 1.]]):
            with self.subTest(matrix=matrix), self.assertRaises(ArithmeticError):
                fast_forecasts.Precision(sparse.csc_matrix(matrix))
            ordering = fast_forecasts.Ordering()
            fast_forecasts.Precision(sparse.csc_matrix([[3., 1.], [1., 3.]]), ordering)
            with self.subTest(reused=matrix), self.assertRaises(ArithmeticError):
                fast_forecasts.Precision(sparse.csc_matrix(matrix), ordering)

    def test_failed_numeric_refactor_invalidates_workspace(self):
        lower = sparse.csc_matrix([[3., 0.], [1., 3.]])
        factor = fast_forecasts.Precision(lower, lower=True)
        with self.assertRaises(ArithmeticError):
            factor._refactor(sparse.csc_matrix([[1., 0.], [2., 1.]]))
        with self.assertRaises(ArithmeticError):
            factor.solve(np.ones(2))
        with self.assertRaises(ArithmeticError):
            with fast_forecasts.checked_factor():
                warnings.warn('Small diagonal', cholmod.CholmodSmallDiagonalWarning)

    def test_assembly_rebuilds_when_row_patterns_change(self):
        rng = np.random.default_rng(1229)
        ordering = fast_forecasts.Ordering()
        raw = sparse.csr_matrix([[1., 0., 2.], [4., 3., 0.]])
        first = ordering.assembler((raw,))
        self.assertIs(ordering.assembler((2 * raw,)), first)
        for design in (raw, raw[::-1], raw[:, [2, 1, 0]], raw[:, [0, 1]]):
            assembly = ordering.assembler((design,))
            weight = rng.random(design.shape[0])
            values = np.zeros(assembly.size)
            assembly.add(0, design.data, weight, values)
            expected = sparse.tril(design.T @ design.multiply(weight[:, None]))
            np.testing.assert_allclose(assembly.matrix(values).toarray(), expected.toarray(), rtol=0, atol=1e-12)
        self.assertIsNot(ordering.assembly, first)

    def test_assembly_rejects_read_only_outputs(self):
        design = sparse.csr_matrix([[1., 2.]])
        assembly = forecast_assembly.Assembly((design,))
        out = np.zeros(assembly.size)
        out.flags.writeable = False
        with self.assertRaisesRegex(ArgumentError, 'WRITEABLE'):
            assembly.add(0, design.data, np.ones(1), out)
        positions = np.empty(3, dtype=np.int32)
        positions.flags.writeable = False
        with self.assertRaisesRegex(ArgumentError, 'WRITEABLE'):
            assembly.kernel.forecast_positions(1, design.indptr, design.indices, assembly.indptr,
                                               assembly.indices, positions.size, positions)


class ForecastTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(1229)
        self.past = [row for year in (2000, 2001, 2002) for row in season(year, rng)
                     if ('AAA:A21' not in (row[0].home, row[0].away) or year != 2001)]
        self.now = [(f, y, None if i % 2 else shot) for i, (f, y, shot) in enumerate(season(2003, rng))]
        self.members = members(self.past + self.now)

    def test_fixed_settings_across_a_weekly_update(self):
        for countries in (True, False):
            for weeks in (0, 1):
                train = self.past + self.now[:weeks]
                targets = [f for f, *_ in self.now[weeks:]]
                net = Europe(train, targets, self.members, 2003, TIERS, countries=countries)
                x = np.linspace(-.5, .5, len(net.location))
                state, hessian, evidence = domestic.conditional(net, x)
                found, _, value, factor = fast_forecasts.factorized_conditional(net, x)
                design = net.design[net.count:]
                expected_variance = np.asarray(design.multiply(splu(hessian.tocsc()).solve(design.T.toarray()).T).sum(1)).ravel()
                np.testing.assert_allclose(found, state, rtol=0, atol=1e-9)
                self.assertAlmostEqual(value, evidence, delta=1e-8)
                np.testing.assert_allclose(factor.row_variances(design), expected_variance, rtol=0, atol=1e-9)
                np.testing.assert_allclose(fast_forecasts.probabilities(net, x), weekly.probabilities(net, x), rtol=0, atol=1e-9)
                prior = net.prior(x)[0]
                solved = splu(hessian.tocsc()).solve(prior.T.toarray())
                expected_prior = np.asarray(prior.multiply(solved.T).sum(1)).ravel()
                np.testing.assert_allclose(factor.row_variances(prior), expected_prior, rtol=0, atol=1e-9)

    def test_nonpositive_start_raises(self):
        net = Europe(self.past, [], self.members, 2003, TIERS)
        with self.assertRaisesRegex(ArithmeticError, 'Nonpositive threshold'):
            fast_forecasts.conditional(net, np.zeros(len(net.location)), np.zeros(len(net.index)))

    def test_base_forecast_without_shots(self):
        targets = [f for f, *_ in self.now]
        net = domestic.Domestic(self.past, targets, self.members, 2003, TIERS, 'base')
        x = np.zeros(len(net.location))
        np.testing.assert_allclose(fast_forecasts.probabilities(net, x), weekly.probabilities(net, x), rtol=0, atol=1e-9)

    def test_ordering_across_networks_and_changing_settings(self):
        targets = [f for f, *_ in self.now]
        changed_shots = [(f, y, None if shot is None else shot + .4) for f, y, shot in self.past]
        first = domestic.Domestic(self.past, targets, self.members, 2003, TIERS, 'clue')
        second = domestic.Domestic(changed_shots, targets, self.members, 2003, TIERS, 'clue')
        ordering = fast_forecasts.Ordering()
        varied = np.linspace(-.8, .7, len(first.location))
        for i, net in enumerate((first, second, first)):
            for x in (np.zeros_like(varied), varied, -varied):
                with self.subTest(network=i, settings=x):
                    state, _, evidence = domestic.conditional(net, x)
                    found, _, value = fast_forecasts.conditional(net, x, ordering=ordering)
                    np.testing.assert_allclose(found, state, rtol=0, atol=1e-9)
                    self.assertAlmostEqual(value, evidence, delta=1e-8)

    def test_spread_updates_at_fixed_settings(self):
        for countries in (True, False):
            with self.subTest(countries=countries):
                net = Europe(self.past, [], self.members, 2003, TIERS, countries=countries)
                x = np.linspace(-.5, .5, len(net.location))
                args = self.past, self.members, 2003, TIERS, x, countries
                old = europe.learn_spreads(*args)
                new = fast_forecasts.learn_spreads(*args)
                self.assertEqual(old.keys(), new.keys())
                for division in old:
                    self.assertAlmostEqual(old[division], new[division], delta=1e-9)

    def test_ghost_club_and_nan_settings(self):
        membership = {**self.members, (1999, 'AAA:Ghost'): 'A1'}
        net = Europe(self.past, [], membership, 2003, TIERS)
        x = np.linspace(-.5, .5, len(net.location))
        state, _, evidence = domestic.conditional(net, x)
        ordering = fast_forecasts.Ordering()
        for _ in range(2):
            found, _, value = fast_forecasts.conditional(net, x, ordering=ordering)
            np.testing.assert_allclose(found, state, rtol=0, atol=1e-9)
            self.assertAlmostEqual(value, evidence, delta=1e-8)
        with self.assertRaises(ArithmeticError):
            fast_forecasts.conditional(net, np.full_like(x, np.nan), ordering=ordering)

    def test_repeated_prior_with_changed_settings_and_spreads(self):
        membership = {**self.members, (1999, 'AAA:Ghost'): 'A1'}
        net = Europe(self.past + self.now, [], membership, 2003, TIERS, effect=.4)
        fast = fast_forecasts.RepeatedPrior(net)
        rng = np.random.default_rng(1229)
        for _ in range(5):
            net.spreads = {d: rng.uniform(.4, 1.7) for d in TIERS}
            x = rng.normal(size=len(net.location))
            a, mean, scale = net.prior(x)
            b, new_mean, new_scale = fast.evaluate(x)
            delta = a - b
            np.testing.assert_allclose(delta.data, 0., rtol=0, atol=1e-14)
            np.testing.assert_array_equal(mean, new_mean)
            np.testing.assert_allclose(scale, new_scale, rtol=0, atol=1e-14)

    def test_newton_iteration_limit_raises(self):
        net = Europe(self.past, [], self.members, 2003, TIERS)
        with patch.object(fast_forecasts.Precision, 'solve', lambda _, grad: 1e-6 * grad):
            with self.assertRaisesRegex(ArithmeticError, 'did not converge'):
                fast_forecasts.conditional(net, np.zeros(len(net.location)))


if __name__ == '__main__':
    unittest.main()
