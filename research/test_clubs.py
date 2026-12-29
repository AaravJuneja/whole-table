# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

from datetime import date
from itertools import permutations
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import numpy as np

from model.placement import slug
from research import live, scores
from research.club_check import judge
from research.clubs import ahead, export, main, network, places, ranges, shares, simulate, square
from research.domestic import Domestic, conditional
from research.predictions import LEAGUES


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
        late = [r for r in self.current if r[0][1] != 'N1' or r[0][0] < '2026-10']
        found = export(self.history, late, 2026, self.rosters, self.settings, date(2026, 12, 29))
        self.assertEqual((found['asOf'], found['leagues'][-1]['asOf']), ('2026-10-15', '2026-09-15'))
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

    def test_chances_match_live_py(self):
        nets = {v: Domestic([], [], {(2026, 'ENG:A'): 'E0'}, 2026, live.TIERS, v) for v in ('clue', 'base')}
        settings = {v: (np.array(net.location) + .5 * np.array(net.width)).tolist() for v, net in nets.items()}
        ratings = json.loads((live.ROOT / 'research' / 'elo.json').read_text())['elo']
        home, away = self.rosters['SP1'][1:]
        for day in (date(2026, 12, 29), date(2027, 1, 5)):
            match = dict(date=day.isoformat(), division='SP1', home=home, away=away)
            expected = live.predict(self.history, 2026, self.current, [match], self.rosters, settings, ratings)['clue'][0]
            league = export(self.history, self.current, 2026, self.rosters, settings['clue'], day)['leagues'][2]
            row, column = ([club['id'] for club in league['clubs']].index(slug(scores.names('footballData')[c])) for c in (home, away))
            np.testing.assert_allclose(league['chances'][row][column], expected, atol=1e-4)

    def test_model_runs_have_the_fitted_spread(self):
        net = network(self.history, self.current, 2026, self.rosters, [('E0', *self.rosters['E0'][:2])], date(2026, 12, 29))
        x = np.zeros(len(net.location))
        states = simulate(net, x, np.random.default_rng(1), 20000)
        clubs = [net.index['club', 2026, c] for c in self.rosters['E0']]
        np.testing.assert_allclose(np.cov(states[clubs]), np.linalg.inv(conditional(net, x)[1].toarray())[np.ix_(clubs, clubs)], rtol=.05)

    def test_the_stronger_club_leads(self):
        for league in self.found['leagues']:
            value = [club['strength']['value'] for club in league['clubs']]
            self.assertGreater(league['ahead'][int(np.argmax(value))][int(np.argmin(value))], .5)

    def test_missing_names_and_results_are_explained(self):
        with self.assertRaisesRegex(ValueError, "club_names.json: .'ENG:Nobody'"):
            export(self.history, self.current, 2026, self.rosters | {'E0': ['ENG:Nobody', *self.rosters['E0'][1:]]}, self.settings, date(2026, 12, 29))
        with self.assertRaisesRegex(ValueError, 'no results yet'):
            export(self.history, [r for r in self.current if r[0][1] != 'N1'], 2026, self.rosters, self.settings, date(2026, 12, 29))

    def test_it_fits_again_only_when_something_changed(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            season = dict(rosters=self.rosters, settings=dict(clue=self.settings), history={y: y for y in range(2022, 2026)})
            (folder / 'season-2026.json').write_text(json.dumps(season))
            batch = dict(made='2026-12-29T00:00Z', matches=[{'date': '2026-12-30'}], sources={'E0': 'one', 'fixtures': 'x'})
            made = mock.Mock(side_effect=lambda *_: {'leagues': []})
            stored = lambda year, files: self.current if year == 2026 else self.history[year]
            output = folder / 'clubs.json'
            with (mock.patch.multiple(live, BRANCH=folder, STORE=folder, load_batches=lambda _: ([batch], ''), stored=stored),
                  mock.patch('research.clubs.export', made), mock.patch('sys.argv', ['clubs', str(output)])):
                for change, fits in ((lambda: None, 1), (lambda: None, 1), (lambda: batch['sources'].update(E0='two'), 2), (lambda: output.write_text('{"in'), 3),
                                     (lambda: None, 3)):
                    change()
                    main()
                    self.assertEqual(made.call_count, fits)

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
        spread = np.array([[.5] * 100, [.4] * 10 + [.6] * 90, [.4] * 90 + [.6] * 10])
        np.testing.assert_array_equal(places(spread)[:, 0], [1, 3])
        np.testing.assert_allclose(ranges(np.arange(1, 101)[None] / 100), [[.0595], [.9505]])
        np.testing.assert_array_equal(ahead(points), [[0, .5, .5], [0, 0, .5], [0, 0, 0]])
        self.assertEqual(square(np.arange(6.), 3), [[None, 0, 1], [2, None, 3], [4, 5, None]])

    def test_the_check_fails_on_each_limit(self):
        good = dict(clubs=100, covered=85, placed=85, claims=100, wrong=5)
        self.assertTrue(judge([good])['passed'])
        for change in ({'covered': 84}, {'placed': 84}, {'wrong': 6}):
            self.assertFalse(judge([good | change])['passed'])


if __name__ == '__main__':
    unittest.main()
