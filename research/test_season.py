from dataclasses import asdict
from datetime import date
from hashlib import sha256
import json
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np

from model import fits, inputs, placement
from research import season


class SavedFits(unittest.TestCase):
    def setUp(self):
        self.matches = tuple(inputs.Fixture(season=2025, day=date(2025, 8, day), competition='League', stage='', home='A', away='B',
                                            home_division='One', away_division='One', venue='nominal', phase='main') for day in (1, 2, 3))
        self.results, self.membership = np.array([0, 1, 2]), {(2025, 'A'): 'One', (2025, 'B'): 'One'}
        self.network = SimpleNamespace(index={('club', 2025, 'A'): 0})
        self.fit = placement.Fit(7, 'cut')
        self.chosen = {'keep': np.array([True, False, True]), 'fixed_coordinates': np.zeros(5), 'shifts': None}
        text = lambda value: sha256(json.dumps(value, default=str).encode()).hexdigest()
        self.identity = {
            'input_manifest': season.SEASONS[2025].manifest, 'final_season': 2025, 'stream': 'cut', 'seed': fits.seed_words(7, 2025, 'cut'),
            'fixture_count': 2, 'outcomes_sha256': sha256(np.array([0, 2], '<i4').tobytes()).hexdigest(),
            'keep_sha256': sha256(self.chosen['keep'].tobytes()).hexdigest(), 'shifts': {}, 'fixed_coordinates': [0.0] * 5,
            'fixtures_sha256': text([asdict(match) for match in self.matches]),
            'membership_sha256': text(sorted(self.membership.items())), 'state_keys': [['club', 2025, 'A']],
            'synthetic': False, 'source': {'commit': 'same', 'working_tree_clean': True},
        }

    def check(self, identity):
        engine = mock.patch.object(season, 'engine', side_effect=lambda commit: 'other' if commit == 'changed' else 'model')
        engine.start()
        self.addCleanup(engine.stop)
        season.check_identity(2025, season.SEASONS[2025].manifest, identity, self.fit, self.matches, self.results, self.membership, self.network, self.chosen)

    def test_the_planned_fit_is_accepted(self):
        self.check(self.identity)

    def test_a_fit_that_differs_anywhere_is_refused(self):
        for key in self.identity:
            with self.subTest(key), self.assertRaisesRegex(ValueError, key):
                self.check({**self.identity, key: {'commit': 'changed', 'working_tree_clean': True} if key == 'source' else 'other'})
        with self.assertRaisesRegex(ValueError, 'source'):
            self.check({**self.identity, 'source': {'commit': 'same', 'working_tree_clean': False}})

    def test_direct_matches_are_counted_again(self):
        old = {'id': 'direct-links', 'status': 'pass', 'values': [{'label': 'Direct matches', 'value': '5', 'limit': 'At least 1'}]}
        self.assertEqual(season.direct_links(old, {'direct': {'matches': 7}})['values'][0]['value'], '7')
        self.assertEqual((season.direct_links(old, {'direct': {'matches': 0}})['status'], old['values'][0]['value']), ('fail', '5'))


if __name__ == '__main__':
    unittest.main()
