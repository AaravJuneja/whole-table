import unittest
from unittest import mock

import numpy as np
from scipy.special import expit

from research import known
from research.test_europe import TIERS, season


OURS = ('A1', 'A2', 'B1')


class KnownTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(2)
        self.rows = [r for y in (2001, 2002, 2003) for r in season(y, rng)]
        self.x = np.zeros(12)

    def invent(self, seed, change=None, rows=None, **options):
        return known.invent(rows or self.rows, OURS, TIERS, self.x, {}, np.random.default_rng(seed), change, **options)

    def test_shares_match_a_count_over_every_pairing(self):
        club, home, line, sizes = np.array([1., .2, -.4, .9, -1.1]), .3, .5, [3, 2]
        rosters, points = [club[:3], club[3:]], lambda gap: .5 * (1 + expit(gap - line) - expit(-gap - line))
        expected = [np.mean([np.mean([np.mean([(points(a - b + home) + points(a - b - home)) / 2 for j, b in enumerate(other) if other is not own or i != j])
                                      for i, a in enumerate(own)]) for other in rosters]) for own in rosters]
        np.testing.assert_allclose(known.roster_figures(club[None], [home], [line], sizes)[0], expected)
        with self.assertRaisesRegex(ValueError, 'two clubs'):
            known.roster_figures(club[None], [home], [line], [4, 1])

    def test_a_club_counts_at_its_average_over_both_halves_of_the_season(self):
        net = known.Europe(self.rows, [], known.members(self.rows), 2003, TIERS)
        a, sizes = known.places(net, OURS)
        state = np.zeros(len(net.index))
        club = net.rosters['A2'][0]
        state[net.index['club', 2003, club]], state[net.index['drift', 2003, club]], state[net.index['europe', 'AAA:A10']] = 1, .4, 9
        found = a @ state
        self.assertEqual((sizes, found[6], abs(found).sum()), ([6, 6, 6], 1.2, 1.2))

    def test_margins_come_as_often_as_the_model_says(self):
        u, lines = (np.arange(200000) + .5) / 200000, (.5, 1.6, 2.6)
        for gap in (-1.2, 0., .7):
            found = known.margins(np.full(len(u), gap), lines, u)
            for k, line in enumerate(lines, 1):
                self.assertAlmostEqual((found >= k).mean(), expit(gap - line), places=4)
                self.assertAlmostEqual((found <= -k).mean(), expit(-gap - line), places=4)

    def test_an_invented_world_keeps_the_schedule_and_hides_the_real_results(self):
        a, share, means = self.invent(3)
        b, again, _ = self.invent(3, rows=[(f, -g, None if s is None else -s) for f, g, s in self.rows])
        self.assertEqual([r[0] for r in a], [r[0] for r in self.rows])
        self.assertEqual(a, b)
        np.testing.assert_array_equal(share, again)
        self.assertAlmostEqual(share.mean(), .5)
        self.assertEqual(means.shape, (3,))

    def test_effects_abroad_change_uefa_results_but_not_the_truth(self):
        def world(effect):
            def change(net, noise, fresh, x):
                noise.update({k: effect * (1 if k[1] == 'AAA' else -1) for k in fresh if k[0] == 'abroad'})
            return self.invent(6, change)
        (plain, truth, _), (rows, same, _) = world(0.), world(20.)
        np.testing.assert_array_equal(truth, same)
        abroad = [f.home[:3] != f.away[:3] for f, *_ in rows]
        self.assertGreater(np.mean([r[1] for r, k in zip(rows, abroad) if k]), 2.9)
        self.assertLess(np.mean([r[1] for r, k in zip(plain, abroad) if k]), 2)

    def test_ranges_hold_the_truth_about_as_often_as_they_say(self):
        held = []
        for seed in range(60):
            rows, share, means = self.invent(seed)
            draws, strength, _ = known.compare(rows, OURS, TIERS, self.x, np.random.default_rng([seed, 1]), draws=400)
            low, high = np.quantile(draws, (.05, .95), axis=0)
            gap = strength[:, 0] - strength[:, 2]
            held.append([*((low <= share) & (share <= high)), np.quantile(gap, .05) <= means[0] - means[2] <= np.quantile(gap, .95)])
        self.assertTrue((np.mean(held, 0) > .78).all(), np.mean(held, 0))
        self.assertLess(np.mean(held), .98)

    def test_the_effect_abroad_widens_the_gap_between_countries(self):
        x = self.x.copy()
        x[4] = 3
        def spread(countries):
            strength = known.compare(self.rows, OURS, TIERS, x, np.random.default_rng(1), countries, draws=1000)[1]
            return (strength[:, 0] - strength[:, 2]).std()
        self.assertGreater(spread(True), 1.2 * spread(False))

    def test_a_fixed_effect_replaces_the_fitted_one(self):
        fitted = np.exp(known.Europe(self.rows, [], known.members(self.rows), 2003, TIERS).settings(self.x)[4])
        def spread(effect):
            _, strength, spreads = known.compare(self.rows, OURS, TIERS, self.x, np.random.default_rng(1), draws=1000, spreads={'A1': .8}, effect=effect)
            self.assertEqual(spreads, {'A1': .8})
            return (strength[:, 0] - strength[:, 2]).std()
        self.assertAlmostEqual(spread(None), spread(fitted))
        self.assertGreater(spread(2.), 1.2 * spread(fitted))

    def test_uncertain_settings_widen_the_ranges(self):
        def spread(cover):
            share, strength, _ = known.compare(self.rows, OURS, TIERS, self.x, np.random.default_rng(1), draws=4000, spreads={}, cover=cover)
            self.assertEqual(share.shape, (4000, 3))
            return (strength - strength.mean(1, keepdims=True)).std(0).mean()
        fixed = spread(None)
        self.assertAlmostEqual(spread(1e-12 * np.eye(12)) / fixed, 1, delta=.05)
        self.assertGreater(spread(np.eye(12)), 1.04 * fixed)

    def test_settings_vary_in_opposite_pairs_along_their_covariance(self):
        way, seen, real = np.linspace(-1, 2, 12), [], known.conditional
        cover = np.outer(way, way) + 1e-10 * np.eye(12)
        start = np.full(12, .1)
        with mock.patch.object(known, 'conditional', side_effect=lambda net, x, *a: seen.append(np.array(x)) or real(net, x, *a)):
            known.compare(self.rows, OURS, TIERS, start, np.random.default_rng(1), draws=80, spreads={}, cover=cover)
        moves = np.array(seen[-known.MEMBERS:]) - start
        np.testing.assert_allclose(moves[:4], -moves[4:], atol=1e-9)
        size = moves @ way / (way @ way)
        np.testing.assert_allclose(moves, np.outer(size, way), atol=1e-3)
        self.assertTrue(.3 < np.sqrt((size**2).mean()) < 2.5 and len(set(np.round(abs(size), 6))) == 4)

    def test_ranges_and_claims_must_hold_at_every_effect(self):
        rng = np.random.default_rng(1)
        near, wide = rng.normal([0, 1], .1, (4000, 2)), rng.normal([0, 1], 1, (4000, 2))
        both, alone = known.verdict(near, wide), known.verdict(near)
        np.testing.assert_allclose(both['share'], np.quantile(wide, (.05, .95), 0))
        np.testing.assert_allclose(alone['share'], np.quantile(near, (.05, .95), 0))
        np.testing.assert_allclose(both['gap'][:, 1, 0], np.quantile(wide[:, 1] - wide[:, 0], (.05, .95)))
        self.assertEqual((alone['ahead'][1, 0], both['ahead'][1, 0]), (1, (wide[:, 1] > wide[:, 0]).mean()))
        shifted = known.verdict(near, near + [1, 0])['share'][:, 0]
        self.assertTrue(shifted[0] < 0 and shifted[1] > 1)

    def test_a_stalled_search_still_reaches_the_same_settings(self):
        net = known.Domestic([(known.own(f, OURS), g, s) for f, g, s in self.rows if f.competition in OURS], [], known.members(self.rows), 2003, TIERS, 'clue')
        found = known.settings(net, self.x)
        stalled = mock.Mock(fun=1., x=found + .1, jac=np.full(12, .6))
        with mock.patch.object(known, 'minimize', return_value=stalled) as search:
            finished = known.settings(net, self.x)
        self.assertEqual(search.call_count, 4)
        np.testing.assert_allclose(finished, found, atol=.2)
        self.assertGreater(abs(finished - stalled.x).max(), .02)

    def newton(self, cost, slope, start=0.):
        """The finishing steps alone, on a function of the first setting. The others already sit at their minimum."""
        stalled = mock.Mock(fun=1., x=np.array([start] + [0.] * 11), jac=np.full(12, .6))
        solve = lambda net, x, state: (None, None, .5 * x @ x - cost(x[0]) - .5 * x[1:] @ x[1:])
        gradient = lambda _, x, step: np.concatenate([[slope(x[0])], x[1:]])
        with mock.patch.multiple(known, minimize=mock.Mock(return_value=stalled), conditional=solve, centered_gradient=gradient):
            return known.settings(None, np.zeros(12))[0]

    def test_finishing_steps_only_accept_a_minimum(self):
        self.assertAlmostEqual(self.newton(lambda x: 5 * (x - .125)**2, lambda x: 10 * (x - .125)), .125)
        with self.assertRaises(np.linalg.LinAlgError):  # curves downwards where the search stalled
            self.newton(lambda x: -(x - .125)**2, lambda x: -2 * (x - .125))
        with self.assertRaises(np.linalg.LinAlgError):  # a step from a valley to the top of a hill
            self.newton(lambda x: 0 if x < .0625 else -1 - (x - .125)**2,
                        lambda x: x - .125 if x < .0625 else -2 * (x - .125))
        with self.assertRaises(ArithmeticError):  # a step to another valley with a worse fit
            self.newton(lambda x: 0 if x < .0625 else 3, lambda x: x - .125)
        self.assertAlmostEqual(self.newton(lambda x: 0 if x < .0625 else .009, lambda x: x - .125), .125)
        with self.assertRaises(ArithmeticError):
            self.newton(lambda x: 0 if x < .0625 else .011, lambda x: x - .125)
        with self.assertRaises(ArithmeticError):  # nothing to compare the new point with
            self.newton(lambda x: np.nan if x < .0625 else 0, lambda x: x - .125)
        with mock.patch.object(np.linalg, 'cholesky', return_value=np.full((12, 12), np.nan)), self.assertRaises(ArithmeticError):
            self.newton(lambda x: 5 * (x - .125)**2, lambda x: 10 * (x - .125))

    def test_finishing_steps_cannot_move_far_even_when_the_cost_allows_it(self):
        with self.assertRaises(ArithmeticError):
            self.newton(lambda x: 0 if x < .5 else .009, lambda x: x - 1)

    def test_the_search_can_need_several_finishing_steps(self):
        def steep(scale):
            return (lambda x: scale * ((x / scale)**2 / 2 + .075 * (x / scale)**4),
                    lambda x: x / scale + .3 * (x / scale)**3)
        cost, slope = steep(.05)
        self.assertLessEqual(slope(self.newton(cost, slope, .15)), .5)
        with self.assertRaises(ArithmeticError):  # four steps aren't enough
            self.newton(*steep(.005), .15)

    def test_settings_come_from_our_leagues_and_the_comparison_uses_what_was_learned(self):
        ours, seen = ('A1', 'B1'), {}
        def settings(net, start, curvature, *, fast):
            seen.update(rows=net.count, divisions=set(net.membership.values()))
            return self.x
        with mock.patch.object(known, 'settings', settings), mock.patch.object(known, 'learn_spreads', return_value={'A1': .5}), mock.patch.object(known, 'compare', wraps=known.compare) as compare:
            _, _, x, spreads = known.figures(self.rows, ours, TIERS, np.random.default_rng(1), draws=48, cover=1e-9 * np.eye(12))
        self.assertEqual(seen, dict(rows=sum(f.competition != 'A2' for f, *_ in self.rows), divisions=set(ours)))
        self.assertEqual(spreads, {'A1': .5})
        self.assertIsNotNone(compare.call_args.kwargs['cover'])

    def test_league_gaps_and_draws_can_follow_real_football(self):
        wide, near = ([self.invent(s, level=n)[2].std() for s in range(20)] for n in (400, 50))
        self.assertGreater(np.mean(wide), 3 * np.mean(near))
        rate = lambda line: np.mean([r[1] == 0 for s in range(8) for r in self.invent(s, centers={('threshold', c): line for c in ('AAA', 'BAA', 'UEFA')})[0]])
        self.assertGreater(rate(.9), rate(.4) + .05)


if __name__ == '__main__':
    unittest.main()
