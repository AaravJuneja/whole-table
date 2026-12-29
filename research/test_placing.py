from datetime import date
import unittest

import numpy as np
from scipy import sparse
from scipy.special import expit

from model.inputs import Fixture
from research import placing
from research.domestic import likelihood
from research.europe import Europe
from research.known import ELO, compare, members
from research.test_europe import TIERS, season


OURS = 'A1', 'A2', 'B1'


def slope(net, x, z):
    """The gradient of the log density at `z`, from the original solver's matrices."""
    u, v, w, left, right, q, target, _ = likelihood(net, x)
    return u.T @ expit(-(u @ z + left)) + v.T @ expit(-(v @ z + right)) + w.T @ (1 / np.expm1(w @ z)) - q.T @ (q @ z - target)


class PlacingTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(1)
        self.rows = [r for y in (2001, 2002, 2003) for r in season(y, rng)]
        cups = []
        for y in (2001, 2002, 2003):
            for i in range(6):
                f = Fixture(y, date(y, 9, 3 + 7 * (i // 2)), 'FA Cup', '', f'AAA:A1{i}', f'AAA:A2{i}', 'A1', 'A2', 'nominal', 'main')
                cups.append((f, int(rng.integers(-1, 3)), None))
        self.rows = sorted(self.rows + cups, key=lambda r: (r[0].day, r[0].key))
        self.members, self.x = members(self.rows), np.zeros(12)
        self.net = self.build(self.rows)

    def build(self, rows):
        return placing.Shifted(rows, [], self.members, 2003, TIERS, {})

    def test_strength_is_the_average_club_against_the_other_divisions(self):
        z = np.random.default_rng(2).standard_normal(len(self.net.index))
        club = lambda d, i: z[self.net.index['club', 2003, f'{d[0]}AA:{d}{i}']] + .5 * z[self.net.index['drift', 2003, f'{d[0]}AA:{d}{i}']]
        mean = {d: np.mean([club(d, i) for i in range(6)]) for d in OURS}
        expected = [ELO * (mean[d] - np.mean([mean[o] for o in OURS if o != d])) for d in OURS]
        np.testing.assert_allclose(placing.strengths(self.net, OURS) @ z, expected)

    def test_a_shift_moves_only_the_first_level_of_its_division(self):
        moved = self.build(self.rows)
        moved.shifts = {'B1': 1.}
        change = moved.prior(self.x)[1] - self.net.prior(self.x)[1]
        self.assertEqual({k: change[i] for k, i in self.net.index.items() if change[i]}, {('division', 2001, 'B1'): 1.})

    def test_a_higher_start_raises_a_division_a_little(self):
        full = placing.estimate(self.net, OURS, self.x)
        found = placing.starting(self.build, self.rows, OURS, self.x, full)
        for d in OURS:
            self.assertTrue(0 < found[d, 1] < placing.SHIFT and -placing.SHIFT < found[d, -1] < 0)

    def test_removing_evidence_drops_the_right_matches(self):
        full = placing.estimate(self.net, OURS, self.x)
        ledger, found = placing.removed(self.build, self.rows, OURS, self.x, full)
        keep = [r for r in self.rows if r[0].competition != 'FA Cup']
        value, variance = placing.estimate(self.build(keep), OURS, self.x)
        np.testing.assert_allclose(found['all-cups'][0], value - full[0])
        np.testing.assert_allclose(found['all-cups'][1], variance - full[1])
        self.assertEqual(ledger['cuts']['all-cups']['dropped_matches'], 18)

    def test_samples_follow_the_exact_model(self):
        rows = [r for r in self.rows if r[0].season == 2001]
        net = Europe(rows, [], members(rows), 2001, TIERS)
        drawn, taken, center = placing.sample(net, self.x, sparse.identity(len(net.index), format='csr'), np.random.default_rng(3), 4000)
        self.assertGreater(taken, .8)
        # At the exact distribution the slope averages zero, and state times slope averages minus one.
        slopes = np.array([slope(net, self.x, z) for z in drawn])
        away = drawn - drawn.mean(0)
        self.assertLess(abs(slopes.mean(0) / slopes.std(0)).max(), 5 / np.sqrt(len(slopes)))
        np.testing.assert_allclose((away * slopes).mean(0), -1, atol=.2)
        # The normal approximation alone fails the same test.
        self.assertGreater(abs((drawn.mean(0) - center) / drawn.std(0)).max(), .1)

    def test_the_exact_comparison_agrees_with_the_method_on_easy_data(self):
        cover = .01 * np.eye(12)
        found, taken = placing.exact(self.rows, OURS, TIERS, self.x, cover, {}, np.random.default_rng(4), points=40, draws=50)
        self.assertEqual(found.shape, (40, 50, 3))
        self.assertGreater(taken, .7)
        usual = compare(self.rows, OURS, TIERS, self.x, np.random.default_rng(5), spreads={}, cover=cover, draws=4000, fast=True)[0]
        np.testing.assert_allclose(found.mean((0, 1)), usual.mean(0), atol=.015)
        np.testing.assert_allclose(found.std((0, 1)), usual.std(0), rtol=.15)

    def test_second_tier_forecasts_never_see_their_own_week(self):
        def run(rows):
            return placing.second_tiers(rows, {'A2': 'A1'}, TIERS, self.x, {}, np.random.default_rng(6))['A2']
        first = run(self.rows)
        self.assertEqual(first['matches'], 18)
        cups = [(f, g) for f, g, _ in self.rows if f.competition == 'FA Cup']
        self.assertEqual(first['points'], sum(.5 - .5 * np.sign(g) for _, g in cups))
        last = max(f.day for f, _ in cups)
        flipped = [(f, -3, s) if f.day >= last else (f, g, s) for f, g, s in self.rows]
        second = run(flipped)
        self.assertEqual((second['forecast'], second['variance']), (first['forecast'], first['variance']))
        self.assertGreaterEqual(second['points'], first['points'])


if __name__ == '__main__':
    unittest.main()
