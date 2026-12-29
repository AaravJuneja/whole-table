# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

from datetime import date
from itertools import permutations
import unittest

import numpy as np

from research import live, scores
from research.club_check import judge
from research.clubs import ahead, export, network, places, shares, square
from research.predictions import LEAGUES
from research.weekly import probabilities


def small():
    """Three real clubs in each of our divisions, who play each other in five seasons. The first always beats the last."""
    names = sorted(scores.names('footballData'), reverse=True)
    rosters = {div: [names.pop(max(i for i, n in enumerate(names) if n.startswith(live.country(div)))) for _ in range(3)] for div in LEAGUES}
    seasons = {year: [] for year in range(2022, 2027)}
    for year, rows in seasons.items():
        for div, clubs in rosters.items():
            for i, (a, b) in enumerate(permutations(range(3), 2)):
                day = date(year, 9 + i // 3, 1 + 7 * (i % 3)).isoformat()
                rows.append([[day, div, clubs[a], clubs[b]], b - a if 0 in (a, b) else 0, None, ''])
    return seasons, rosters


class ClubTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seasons, cls.rosters = small()
        cls.history, cls.current = {y: seasons[y] for y in range(2022, 2026)}, seasons[2026]
        net = network(cls.history, cls.current, 2026, cls.rosters, [('E0', *cls.rosters['E0'][:2])], date(2026, 12, 29))
        cls.settings = net.location
        cls.found = export(cls.history, cls.current, 2026, cls.rosters, cls.settings, date(2026, 12, 29))

    def test_every_club_and_pair_under_the_site_names(self):
        self.assertEqual((self.found['season'], self.found['asOf'], [league['id'] for league in self.found['leagues']]), ('2026/27', '2026-10-15', list(LEAGUES.values())))
        for league in self.found['leagues']:
            ids = [club['id'] for club in league['clubs']]
            self.assertEqual(ids, sorted(ids))
            for i, j in permutations(range(3), 2):
                self.assertAlmostEqual(sum(league['chances'][i][j]), 1, places=3)
                self.assertAlmostEqual(league['ahead'][i][j] + league['ahead'][j][i], 1, places=3)
            self.assertEqual([(league['chances'][i][i], league['ahead'][i][i]) for i in range(3)], [(None, None)] * 3)

    def test_the_winner_is_strongest_and_estimates_add_up(self):
        for (div, clubs), league in zip(self.rosters.items(), self.found['leagues'], strict=True):
            order = [scores.names('footballData')[c].lower().replace(':', '-') for c in clubs]
            value = {club['id']: club['strength']['value'] for club in league['clubs']}
            self.assertEqual(max(value, key=value.get), order[0], div)
            self.assertAlmostEqual(sum(value.values()) / 3, .5, places=3)
            for club in league['clubs']:
                self.assertTrue(club['strength']['low'] < club['strength']['value'] < club['strength']['high'])
                self.assertTrue(1 <= club['rank']['best'] <= club['rank']['worst'] <= club['rank']['of'] == 3)

    def test_chances_are_the_live_ones_for_the_same_match(self):
        home, away = self.rosters['SP1'][1:]
        net = network(self.history, self.current, 2026, self.rosters, [('SP1', home, away)], date(2026, 12, 29))
        league, ids = self.found['leagues'][2], scores.names('footballData')
        row, column = ([club['id'] for club in league['clubs']].index(ids[c].lower().replace(':', '-')) for c in (home, away))
        np.testing.assert_allclose(league['chances'][row][column], probabilities(net, np.zeros(len(net.location)))[0], atol=1e-4)

    def test_shares_places_and_leads(self):
        net = network(self.history, self.current, 2026, self.rosters, [('E0', a, b) for a, b in permutations(self.rosters['E0'], 2)], date(2026, 12, 29))
        states = np.zeros((len(net.index), 2))
        states[net.positive] = .5
        for club, strength in zip(self.rosters['E0'], (1, 0, -1), strict=True):
            states[net.index['club', 2026, club]] = strength, 0
        points, = shares(net, np.zeros(len(net.location)), states, [3])
        np.testing.assert_allclose(points.sum(0), 1.5)
        np.testing.assert_allclose(points[:, 1], .5)
        self.assertTrue(points[0, 0] > points[1, 0] > points[2, 0])
        np.testing.assert_allclose(points[0, 0] + points[2, 0], 1)
        np.testing.assert_array_equal(places(points), [[1, 1, 1], [1, 2, 3]])
        np.testing.assert_array_equal(ahead(points), [[0, .5, .5], [0, 0, .5], [0, 0, 0]])
        self.assertEqual(square(np.arange(6.), 3), [[None, 0, 1], [2, None, 3], [4, 5, None]])

    def test_the_check_fails_on_each_limit(self):
        good = dict(clubs=100, covered=85, placed=85, claims=100, wrong=5)
        self.assertTrue(judge([good])['passed'])
        for change in ({'covered': 84}, {'placed': 84}, {'wrong': 6}):
            self.assertFalse(judge([good | change])['passed'])


if __name__ == '__main__':
    unittest.main()
