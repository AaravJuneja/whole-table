# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

from datetime import date
import unittest
from unittest import mock

import numpy as np

from model import inputs
from model.strength import Network, log_probability
from research import quick


CLUBS = 'ENG:A', 'ENG:B', 'ENG:C'


def match(day, home, away, competition='One'):
    return inputs.Fixture(season=2026, day=date(2026, 9, day), competition=competition, stage='', home=home, away=away,
                          home_division='One', away_division='One', venue='nominal', phase='main')


class Update(unittest.TestCase):
    def setUp(self):
        self.network = Network([match(1, *CLUBS[:2])], {(2026, club): 'One' for club in CLUBS}, 2026)
        rng = np.random.default_rng(7)
        self.states = rng.normal(0, .5, (8000, len(self.network.index)))
        self.states[:, self.network.thresholds] = .4
        self.a = self.states[:, self.network.index['club', 2026, 'ENG:A']]

    def test_weights_give_the_exact_answer(self):
        new = [match(2, 'ENG:A', 'ENG:B'), match(3, 'ENG:C', 'ENG:A')]
        weights, shape, share = quick.weigh(self.network, self.states, new, [0, 2])
        index = self.network.index
        gap = lambda x, y: (self.states[:, index['club', 2026, x]] - self.states[:, index['club', 2026, y]]
                            + self.states[:, index['home', 'ENG']])
        chance = (np.exp(log_probability(gap('ENG:A', 'ENG:B'), .4, 0)) * np.exp(log_probability(gap('ENG:C', 'ENG:A'), .4, 2)))
        self.assertAlmostEqual(weights @ self.a, chance @ self.a / chance.sum(), delta=.005)
        self.assertGreater(weights @ self.a, self.a.mean() + .05)  # two wins make a club stronger, not weaker
        self.assertLess(shape, .5)
        self.assertTrue(.5 < share < 1)

    def test_the_update_moves_the_draws(self):
        new = [match(2, 'ENG:A', 'ENG:B')]
        weights, *_ = quick.weigh(self.network, self.states, new, [0])
        states, quality = quick.update(self.network, self.states, new, [0])
        self.assertEqual(states.shape, (quick.DRAWS, len(self.network.index)))
        self.assertAlmostEqual(states[:, self.network.index['club', 2026, 'ENG:A']].mean(), weights @ self.a, delta=.02)
        self.assertEqual(quality['matches'], 1)

    def test_no_new_match_keeps_the_saved_ranking(self):
        states, quality = quick.update(self.network, self.states, [], [])
        np.testing.assert_array_equal(states, self.states[::4])
        self.assertIsNone(quality)

    def test_too_much_news_needs_a_full_fit(self):
        for limit, value in (('SHARE', 1.), ('SHAPE', -9.)):
            with mock.patch.object(quick, limit, value), self.assertRaisesRegex(quick.FitNeeded, 'too few draws'):
                quick.update(self.network, self.states, [match(2, 'ENG:A', 'ENG:B')], [0])

    def test_a_new_club_or_first_european_match_needs_a_full_fit(self):
        for new in (match(2, 'ENG:A', 'ENG:D'), match(2, 'ENG:A', 'ENG:B', 'Champions League')):
            with self.assertRaisesRegex(quick.FitNeeded, 'Not in the saved fit'):
                quick.update(self.network, self.states, [new], [0])


class Limits(unittest.TestCase):
    def rows(self, **change):
        pair = {'a': 'x', 'b': 'y', 'status': 'not_separated', 'aAhead': .9, 'bAhead': .1}
        return {'whole': {'x': {'value': .5, 'low': .4, 'high': .6} | change.get('whole', {})},
                'rank': {'x': {'best': 1, 'worst': 2} | change.get('rank', {})}, 'pairs': [pair | change.get('pair', {})]}

    def test_each_limit(self):
        full = self.rows()
        for change, passed in (({}, True), ({'whole': {'value': .507}}, True), ({'whole': {'value': .508}}, False),
                               ({'whole': {'low': .386}}, True), ({'whole': {'high': .616}}, False),
                               ({'rank': {'worst': 3}}, True), ({'rank': {'worst': 4}}, False),
                               ({'pair': {'status': 'a_stronger'}}, False)):
            self.assertEqual(quick.differences(self.rows(**change), full)['passed'], passed, change)

    def test_a_pair_near_the_limit_may_differ(self):
        full = self.rows(pair={'aAhead': .95})
        self.assertTrue(quick.differences(self.rows(pair={'status': 'a_stronger', 'aAhead': .956}), full)['passed'])

    def test_too_few_trials_is_no_pass(self):
        row = {'passed': True}
        self.assertFalse(quick.report([row] * 19 + [{'refused': 'x'}] * 9)['passed'])
        self.assertTrue(quick.report([row] * 20)['passed'])
        self.assertFalse(quick.report([row] * 20 + [{'passed': False}])['passed'])


if __name__ == '__main__':
    unittest.main()
