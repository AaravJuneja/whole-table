from datetime import date
import unittest

import numpy as np

from model.inputs import Fixture
from research.elo import elo


TIERS = {'L1': 1, 'L2': 2}
SHOTS = dict(shot_step=.05, early=.5, carry=.8, mover=-.1)


def match(year, day, home, away, div='L1'):
    return Fixture(year, date(year, 8, day), div, '', 'XX:' + home, 'XX:' + away, div, div, 'nominal', 'main')


class EloTests(unittest.TestCase):
    def setUp(self):
        self.rows = [(match(2000, 1, 'A', 'B'), 2, .4), (match(2000, 1, 'C', 'D', 'L2'), 0, None),
                     (match(2000, 8, 'B', 'A'), -1, -.2), (match(2000, 8, 'D', 'C', 'L2'), 1, .1),
                     (match(2001, 1, 'A', 'D'), 3, 1.), (match(2001, 1, 'C', 'B', 'L2'), -1, -.3),
                     (match(2001, 8, 'D', 'A'), 0, .2), (match(2001, 8, 'B', 'C', 'L2'), 1, .5)]

    def test_forecasts_are_probabilities(self):
        p = elo(self.rows, TIERS, SHOTS)
        self.assertTrue((p > 0).all())
        np.testing.assert_allclose(p.sum(1), 1)

    def test_same_day_and_later_results_never_change_a_forecast(self):
        before = elo(self.rows, TIERS, SHOTS)
        for start in {f.day for f, _, _ in self.rows}:
            after = elo([(f, -3, -2.) if f.day >= start else (f, g, s) for f, g, s in self.rows], TIERS, SHOTS)
            early = np.array([f.day <= start for f, _, _ in self.rows])
            np.testing.assert_array_equal(before[early], after[early])
            if not early.all():
                self.assertGreater(abs(before - after)[~early].max(), .001)

    def test_input_order_does_not_matter(self):
        np.testing.assert_allclose(elo(self.rows[::-1], TIERS, SHOTS)[::-1], elo(self.rows, TIERS, SHOTS))

    def test_cup_matches_are_rejected(self):
        cup = Fixture(2000, date(2000, 9, 1), 'Cup', '', 'XX:A', 'XX:C', 'L1', 'L2', 'nominal', 'main')
        with self.assertRaisesRegex(ValueError, 'league'):
            elo([(cup, 1, None)], TIERS, SHOTS)


if __name__ == '__main__':
    unittest.main()
