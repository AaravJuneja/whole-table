import unittest

import numpy as np

from research.provisional import provisional


class ProvisionalTests(unittest.TestCase):
    def setUp(self):
        run = {'commit': 'abc', 'inputManifest': 'def', 'draws': 1000}
        row = lambda name, status: {'id': name, 'checks': [{'status': 'pass'}, {'status': status}]}
        self.findings = {'kind': 'findings', 'model': run,
                         'divisions': [row('a', 'pass'), row('b', 'review'), row('c', 'pass')]}
        self.metadata = {'synthetic': False, 'commit': 'abc', 'input_manifest': 'def', 'draws': 1000}
        noise = np.random.default_rng(1).normal(0, .01, (3, 1000))
        self.whole = {'a': .7 + noise[0], 'b': .4 + noise[1], 'c': .4 + noise[2]}

    def test_every_division_is_ranked_and_open_checks_are_marked(self):
        result = provisional(self.findings, self.metadata, self.whole)
        rows = {row['id']: row for row in result['divisions']}
        self.assertEqual(rows['a']['rank'], {'best': 1, 'worst': 1, 'of': 3})
        self.assertEqual(rows['b']['rank'], {'best': 2, 'worst': 3, 'of': 3})
        self.assertEqual([row['unresolved'] for row in result['divisions']], [False, True, False])
        self.assertEqual([pair['status'] for pair in result['pairs']], ['a_stronger', 'a_stronger', 'not_separated'])

    def test_draws_from_another_run_are_refused(self):
        for key, value in {'commit': 'x', 'input_manifest': 'x', 'draws': 5, 'synthetic': True}.items():
            with self.subTest(key), self.assertRaisesRegex(ValueError, 'different runs'):
                provisional(self.findings, {**self.metadata, key: value}, self.whole)

    def test_missing_division_is_refused(self):
        del self.whole['c']
        with self.assertRaisesRegex(ValueError, 'every division'):
            provisional(self.findings, self.metadata, self.whole)


if __name__ == '__main__':
    unittest.main()
