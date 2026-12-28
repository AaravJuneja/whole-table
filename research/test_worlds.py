import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import numpy as np

from research import worlds


class JudgeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.made = dict(commit='abc', input='def', seed=7)
        patch = mock.patch.object(worlds, 'digest', return_value='def')
        patch.start()
        self.addCleanup(patch.stop)

    def save(self, number, scenario=1, miss=(), claim=(), **changes):
        """A world whose first two divisions are level apart from .001, the others far apart. `miss` lists divisions outside their range."""
        share = np.array([.5, .501, .1, .2, .3, .4, .6, .7, .8])
        low, high = share - .01, share + .01
        low[list(miss)] += .02
        high[list(miss)] += .02
        gap, ahead = share[:, None] - share[None], np.full((9, 9), .5)
        for i, j in claim:
            ahead[i, j], ahead[j, i] = .955, .045
        row = dict(scenario=scenario, world=number, made=self.made, share=share.tolist(), means=(1000 * share).tolist(), estimate=(1000 * share).tolist(), sd=[50.] * 9,
                   draw=.25, share_range=[low.tolist(), high.tolist()], alone=[low.tolist(), high.tolist()], gap=[(gap - .01).tolist(), (gap + .01).tolist()], ahead=ahead.tolist())
        (self.folder / f'{scenario}-{number}.json').write_text(json.dumps(row | changes))

    def judge(self, planned, commit='abc'):
        return worlds.judge(self.folder, 7, commit, 1, planned)

    def test_sound_ranges_pass_and_each_limit_can_fail_alone(self):
        for n in range(100):
            self.save(n, miss=[n % 9] if n % 2 else [])
        good = self.judge(100)
        self.assertTrue(good['passed'])
        self.assertAlmostEqual(good['coverage'], 1 - .5 / 9)
        self.assertEqual((good['close_pairs'], good['claims']), (100, 0))
        for n in range(100):
            self.save(n, miss=[3] if n < 21 else [])   # one division below 80%, the average fine
        self.assertEqual(self.judge(100)['limits'], dict(coverage=True, floor=False, claims=True, failures=True))
        for n in range(100):
            self.save(n, miss=[n % 9, (n + 4) % 9])
        self.assertEqual(self.judge(100)['limits'], dict(coverage=False, floor=False, claims=True, failures=True))

    def test_only_wrong_claims_on_close_pairs_count(self):
        for n in range(100):
            self.save(n, claim=[(1, 0), (2, 3)])   # right on the close pair, wrong on a distant one
        found = self.judge(100)
        self.assertEqual((found['claims'], found['wrong'], found['close_claims'], found['close_wrong'], found['passed']), (200, 100, 100, 0, True))
        for n in range(100):
            self.save(n, claim=[(0, 1)] if n < 5 else [])
        found = self.judge(100)
        self.assertEqual((found['close_wrong'], found['wrong_rate'], found['limits']['claims']), (5, .05, False))

    def test_missing_worlds_count_as_not_covered_and_copies_are_refused(self):
        for n in range(98):
            self.save(n)
        (self.folder / '1-98.json').write_text(json.dumps(dict(scenario=1, world=98, made=self.made, error='Fit failed')))
        found = self.judge(100)
        self.assertEqual((found['lost'], found['limits']['failures']), (2, False))
        self.assertAlmostEqual(found['coverage'], .98)
        self.save(99)
        self.assertTrue(self.judge(100)['passed'])
        with self.assertRaisesRegex(ValueError, 'planned'):
            self.judge(100, commit='other')
        (self.folder / '1-99.json').write_text((self.folder / '1-5.json').read_text())
        with self.assertRaisesRegex(ValueError, 'planned'):
            self.judge(100)

    def test_the_ratio_treats_worlds_as_clusters(self):
        found, top = worlds.ratio([1, 0, 0, 1], [2, 2, 2, 2])
        self.assertAlmostEqual(found, .25)
        self.assertAlmostEqual(top, .25 + 1.645 * np.std([.5, 0, 0, .5], ddof=1) / 2)
        self.assertEqual(worlds.ratio([0, 0], [3, 4]), (0, 1.5))


if __name__ == '__main__':
    unittest.main()
