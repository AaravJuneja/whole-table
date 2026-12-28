import unittest

import numpy as np

from research import known
from research.europe import Europe
from research.test_europe import TIERS, season


class KnownTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(2)
        self.rows = [r for y in (2001, 2002, 2003) for r in season(y, rng)]
        self.x = np.zeros(12)

    def test_shares_average_to_a_half_and_follow_strength(self):
        club = np.array([[1., 0., -1., 1., 0., -1.], [2., 1., 0., 0., -1., -2.]])
        share = known.roster_figures(club, np.full(2, .3), np.full(2, .5), [3, 3])
        np.testing.assert_allclose(share[0], .5, atol=1e-12)
        self.assertGreater(share[1, 0], share[1, 1])
        np.testing.assert_allclose(share.mean(1), .5, atol=1e-12)

    def test_an_invented_world_keeps_the_schedule_and_hides_the_real_results(self):
        a, share, means = known.invent(self.rows, ('A1', 'B1'), TIERS, self.x, {}, np.random.default_rng(3))
        other = [(f, -g, None if s is None else -s) for f, g, s in self.rows]
        b, again, _ = known.invent(other, ('A1', 'B1'), TIERS, self.x, {}, np.random.default_rng(3))
        self.assertEqual([r[0] for r in a], [r[0] for r in self.rows])
        self.assertEqual(a, b)
        np.testing.assert_array_equal(share, again)
        self.assertAlmostEqual(share.mean(), .5)
        self.assertEqual(means.shape, (2,))

    def test_the_method_recovers_a_large_gap(self):
        def change(net, noise, fresh, x):
            noise.update({k: 1.5 if k[2] == 'A1' else -1.5 for k in fresh if k[0] == 'division' and k[1] == 2001})
            noise.update({k: 0. for k in fresh if k[0] == 'abroad'})
        rows, share, _ = known.invent(self.rows, ('A1', 'B1'), TIERS, self.x, {}, np.random.default_rng(4), change)
        found, *_ = known.figures(rows, ('A1', 'B1'), TIERS, np.random.default_rng(5), start=self.x, draws=400)
        self.assertGreater(share[0], .6)
        self.assertGreater(found[:, 0].mean(), .55)

    def test_known_effects_abroad_are_not_part_of_the_truth(self):
        def world(effect):
            def change(net, noise, fresh, x):
                noise.update({k: effect * (1 if k[1] == 'AAA' else -1) for k in fresh if k[0] == 'abroad'})
            return known.invent(self.rows, ('A1', 'B1'), TIERS, self.x, {}, np.random.default_rng(6), change)
        _, plain, _ = world(0.)
        rows, shifted, _ = world(4.)
        np.testing.assert_array_equal(plain, shifted)


if __name__ == '__main__':
    unittest.main()
