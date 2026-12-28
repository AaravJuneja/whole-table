from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu

from research import domestic, europe, fast_forecasts, weekly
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

    def test_cached_order_survives_changes_in_values_and_structure(self):
        ordering = fast_forecasts.Ordering()
        matrices = [sparse.diags(([1., 2.], [5., 6., 7.], [1., 2.]), (-1, 0, 1), format='csc'),
                    sparse.diags(([1., 3.], [6., 7., 8.], [1., 3.]), (-1, 0, 1), format='csc'),
                    sparse.eye(3, format='csc')]
        rhs = np.array([2., 5., -2.])
        for matrix in matrices:
            factor = fast_forecasts.Precision(matrix, ordering)
            np.testing.assert_allclose(factor.solve(rhs), splu(matrix).solve(rhs), rtol=0, atol=1e-12)
            self.assertAlmostEqual(np.log(factor.diagonal).sum(), np.linalg.slogdet(matrix.toarray()).logabsdet)

    def test_reordered_natural_factor_is_discarded(self):
        hessian = sparse.diags(([1., 2.], [5., 6., 7.], [1., 2.]), (-1, 0, 1), format='csc')
        design = sparse.csr_matrix([[1., 2., 0.], [0., -1., 3.]])
        expected = np.diag(design.toarray() @ np.linalg.solve(hessian.toarray(), design.T.toarray()))
        ordering = fast_forecasts.Ordering()
        fast_forecasts.Precision(hessian, ordering)
        natural_order = np.array([1, 2, 0])
        inverse_order = np.argsort(natural_order)

        def reordered(matrix, **options):
            if options['permc_spec'] == 'NATURAL':
                moved = splu(matrix[natural_order, :][:, natural_order].tocsc(), **options)
                return SimpleNamespace(L=moved.L, U=moved.U, perm_r=inverse_order, perm_c=inverse_order,
                                       solve=lambda rhs: moved.solve(rhs[natural_order])[inverse_order])
            return splu(matrix, **options)

        with patch.object(fast_forecasts, 'splu', side_effect=reordered) as factorize:
            factor = fast_forecasts.Precision(hessian, ordering)
        self.assertEqual([call.kwargs['permc_spec'] for call in factorize.call_args_list], ['NATURAL', 'MMD_AT_PLUS_A'])
        np.testing.assert_allclose(factor.row_variances(design), expected, rtol=0, atol=1e-12)

    def test_variance_when_elimination_cancels_an_entry(self):
        lower = sparse.csc_matrix([[1., 0., 0.], [.25, 1., 0.], [.25, 0., 1.]])
        hessian = lower @ lower.T
        # H[2, 1] is nonzero, but eliminating column 0 cancels L[2, 1] exactly.
        # Supply L with that zero omitted, as SuperLU can return it.
        factor = fast_forecasts.Precision(hessian)
        with (patch.object(factor, 'factor', SimpleNamespace(L=lower)),
              patch.object(factor, 'order', np.arange(3)), patch.object(factor, 'diagonal', np.ones(3))):
            result = factor.row_variances(sparse.eye(3, format='csr'))
        np.testing.assert_allclose(result, np.diag(np.linalg.inv(hessian.toarray())), rtol=0, atol=1e-12)

    def test_singular_and_indefinite_precision_raise(self):
        for matrix in ([[1., 1.], [1., 1.]], [[1., 2.], [2., 1.]]):
            with self.subTest(matrix=matrix), self.assertRaises(ArithmeticError):
                fast_forecasts.Precision(sparse.csc_matrix(matrix))
            ordering = fast_forecasts.Ordering()
            fast_forecasts.Precision(sparse.csc_matrix([[3., 1.], [1., 3.]]), ordering)
            with self.subTest(reused=matrix), self.assertRaises(ArithmeticError):
                fast_forecasts.Precision(sparse.csc_matrix(matrix), ordering)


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

    def test_newton_iteration_limit_raises(self):
        net = Europe(self.past, [], self.members, 2003, TIERS)
        with patch.object(fast_forecasts.Precision, 'solve', lambda _, grad: 1e-6 * grad):
            with self.assertRaisesRegex(ArithmeticError, 'did not converge'):
                fast_forecasts.conditional(net, np.zeros(len(net.location)))


if __name__ == '__main__':
    unittest.main()
