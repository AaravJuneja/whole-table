import contextlib
import io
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
        self.made = dict(commit='abc', input='def', seed=7, worlds=[100, 100, 100])

    def save(self, number, scenario=1, miss=(), claim=(), sure=.955, apart=None, **changes):
        """A world whose first two divisions are level apart from .001, the others far apart. `miss` lists divisions outside their range, `apart` one pair outside its gap."""
        share = np.array([.5, .501, .1, .2, .3, .4, .6, .7, .8])
        low, high = share - .01, share + .01
        low[list(miss)] += .02
        high[list(miss)] += .02
        gap, ahead = share[:, None] - share[None], np.full((9, 9), .5)
        ends = np.stack([gap - .01, gap + .01])
        if apart:
            ends[:, apart[0], apart[1]] += .02
            ends[:, apart[1], apart[0]] -= .02
        for i, j in claim:
            ahead[i, j], ahead[j, i] = sure, 1 - sure
        row = dict(scenario=scenario, world=number, made=self.made, share=share.tolist(), means=(1000 * share).tolist(), estimate=(1000 * share).tolist(), sd=[50.] * 9,
                   draw=.25, share_range=[low.tolist(), high.tolist()], alone=[low.tolist(), high.tolist()], gap=ends.tolist(), ahead=ahead.tolist())
        (self.folder / f'{scenario}-{number}.json').write_text(json.dumps(row | changes))

    def judge(self, **changes):
        return worlds.judge(worlds.collect(self.folder, self.made), self.made | changes, 1)

    def test_sound_ranges_pass_and_each_limit_can_fail_alone(self):
        for n in range(100):
            self.save(n, miss=[n % 9] if n % 2 else [])
        good = self.judge()
        self.assertTrue(good['passed'])
        self.assertAlmostEqual(good['coverage'], 1 - .5 / 9)
        self.assertEqual((good['close_pairs'], good['claims']), (100, 0))
        for n in range(100):
            self.save(n, miss=[3] if n < 21 else [])   # one division below 80%, the average fine
        self.assertEqual(self.judge()['limits'], dict(coverage=True, floor=False, claims=True, failures=True))
        for n in range(100):
            self.save(n, miss=[n % 9, (n + 4) % 9])
        self.assertEqual(self.judge()['limits'], dict(coverage=False, floor=False, claims=True, failures=True))

    def test_coverage_and_pairs_on_both_sides_of_their_limits(self):
        for two, passed in ((27, True), (28, False)):   # one missed division in most worlds, two in the others
            for n in range(100):
                self.save(n, miss=[n % 9, (n + 4) % 9][:1 + (n < two)])
            found = self.judge()
            each = np.array([7 / 9] * two + [8 / 9] * (100 - two))
            self.assertAlmostEqual(found['coverage_bound'], each.mean() - 1.645 * each.std(ddof=1) / 10)
            self.assertEqual(found['limits']['coverage'], passed)
        for missed, passed in ((20, True), (21, False)):
            for n in range(100):
                self.save(n, apart=(7, 2) if n < missed else None)
            found = self.judge()
            self.assertEqual((found['coverage'], found['limits']['floor']), (1, passed))

    def test_only_wrong_claims_on_close_pairs_count(self):
        for n in range(100):
            self.save(n, claim=[(1, 0), (2, 3)])   # right on the close pair, wrong on a distant one
        found = self.judge()
        self.assertEqual((found['claims'], found['wrong'], found['close_claims'], found['close_wrong'], found['passed']), (200, 100, 100, 0, True))
        for n in range(100):
            self.save(n, claim=[(0, 1)] if n < 5 else [])
        found = self.judge()
        self.assertEqual((found['close_wrong'], found['wrong_rate'], found['limits']['claims']), (5, .05, False))

    def test_a_claim_needs_95_5_percent(self):
        for sure, claims in ((.955, 100), (.9549, 0)):
            for n in range(100):
                self.save(n, claim=[(0, 1)], sure=sure)
            self.assertEqual(self.judge()['close_claims'], claims)

    def test_missing_worlds_count_as_not_covered_and_copies_are_refused(self):
        for n in range(98):
            self.save(n)
        (self.folder / '1-98.json').write_text(json.dumps(dict(scenario=1, world=98, made=self.made, error='Fit failed')))
        found = self.judge()
        self.assertEqual((found['lost'], found['limits']['failures']), (2, False))
        self.assertAlmostEqual(found['coverage'], .98)
        self.save(99)
        self.assertTrue(self.judge()['passed'])
        with self.assertRaisesRegex(ValueError, 'planned'):
            self.judge(commit='other')
        (self.folder / '1-99.json').write_text((self.folder / '1-5.json').read_text())
        with self.assertRaisesRegex(ValueError, 'planned'):
            self.judge()

    def test_the_ratio_treats_worlds_as_clusters(self):
        found, top = worlds.ratio([1, 0, 0, 1], [2, 2, 2, 2])
        self.assertAlmostEqual(found, .25)
        self.assertAlmostEqual(top, .25 + 1.645 * np.std([.5, 0, 0, .5], ddof=1) / 2)
        self.assertEqual(worlds.ratio([0, 0], [3, 4]), (0, 1.5))
        self.assertEqual(worlds.ratio([0, 0], [0, 0]), (None, 1.5))

    def test_no_world_at_all_is_a_failure(self):
        self.assertEqual(self.judge(), dict(worlds=100, lost=100, passed=False))


class WorldTests(unittest.TestCase):
    def test_a_world_is_judged_under_both_effects(self):
        x, wide = np.zeros(12), np.eye(12)
        held = [], {}, x, wide, wide, {}
        verdict = lambda *runs: dict(share=np.full((2, 9), len(runs)), gap=np.full((2, 9, 9), len(runs)), ahead=np.full((9, 9), len(runs)))
        with (mock.patch.object(worlds.known, 'invent', return_value=([(None, 0, None)], np.zeros(9), np.zeros(9))),
              mock.patch.object(worlds.known, 'figures', return_value=('fitted', np.ones((3, 9)), x, {'E0': .5})) as figures,
              mock.patch.object(worlds.known, 'compare', return_value=('larger', None)) as compare, mock.patch.object(worlds.known, 'verdict', side_effect=verdict) as both):
            found = worlds.world(held, 1, 0, 7)
        self.assertEqual(both.call_args_list, [mock.call('fitted', 'larger'), mock.call('fitted')])
        self.assertAlmostEqual(compare.call_args.kwargs['effect'] * worlds.known.ELO, 50)
        self.assertEqual(compare.call_args.kwargs['spreads'], {'E0': .5})
        self.assertIs(compare.call_args.kwargs['cover'], figures.call_args.kwargs['cover'])
        self.assertAlmostEqual(found['effect'], worlds.known.ELO * np.exp(worlds.PRIOR_LOCATION[4]))
        self.assertEqual((found['share_range'][0][0], found['gap'][0][0][0], found['ahead'][0][0], found['alone'][0][0]), (2, 2, 2, 1))


class PlanTests(unittest.TestCase):
    def command(self, *words):
        with mock.patch('sys.argv', ['worlds', *words]), contextlib.redirect_stdout(io.StringIO()):
            worlds.main()

    def test_a_counted_run_needs_its_published_plan_and_a_pilot_its_own_seed(self):
        made = dict(commit='abc', input='def', seed=7, worlds=[200, 200, 100])
        with (mock.patch.object(worlds, 'plan', side_effect=lambda seed, planned: made | dict(seed=seed, worlds=list(planned))), mock.patch.object(worlds, 'run') as run,
              mock.patch.object(worlds, 'published', side_effect=ValueError('Publish')) as published):
            with self.assertRaisesRegex(ValueError, 'Publish'):
                self.command('run', '7', '1', '0', '3')
            published.assert_called_once_with(worlds.token(made))
            for wrong in (('run', '2026122804', '1', '0', '3'), ('run', '7', '1', '0', '3', '--pilot')):
                with self.assertRaisesRegex(ValueError, 'pilot seed'):
                    self.command(*wrong)
            run.assert_not_called()
            self.command('run', '2026122804', '1', '0', '3', '--pilot')
            tried = made | dict(seed=2026122804, worlds=[20, 20, 4])
            run.assert_called_once_with(worlds.HOME / worlds.token(tried)[:12], tried, 1, 0, 3)

    def test_a_counted_run_is_closed_before_anyone_sees_a_result(self):
        made = dict(commit='abc', input='def', seed=7, worlds=[1, 1, 1])
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'HOME', Path(home)), mock.patch.object(worlds, 'plan', return_value=made),
              mock.patch.object(worlds, 'published'), mock.patch.object(worlds, 'judge', return_value={}) as judge,
              mock.patch.object(worlds, 'read'), mock.patch.object(worlds, 'world', return_value={})):
            for k in '12':
                self.command('run', '7', k, '0', '0')
            with self.assertRaisesRegex(ValueError, '1 worlds have not run'):
                self.command('judge', '7')
            judge.assert_not_called()
            self.command('judge', '7', '--missing')
            self.command('judge', '7')   # the same worlds may be read again
            with self.assertRaisesRegex(ValueError, 'closed'):
                self.command('run', '7', '3', '0', '0')
            folder, = Path(home).iterdir()
            with self.assertRaisesRegex(ValueError, 'closed'):   # a world that was still running when the run closed
                worlds.save(folder, folder / '3-0.json', {})
            self.assertEqual(judge.call_args.args[0].keys(), {'1-0.json', '2-0.json'})
            for name in ('3-0.json', '1-0.json'):   # one more world, or another version of one
                kept = (folder / name).read_text() if (folder / name).exists() else None
                (folder / name).write_text('{}')
                with self.assertRaisesRegex(ValueError, 'changed after'):
                    self.command('judge', '7')
                (folder / name).unlink() if kept is None else (folder / name).write_text(kept)
            self.assertEqual(judge.call_count, 6)

    def test_worlds_use_the_input_that_was_hashed(self):
        with tempfile.NamedTemporaryFile('w') as file, mock.patch.object(worlds, 'INPUT', Path(file.name)), self.assertRaisesRegex(RuntimeError, 'input changed'):
            worlds.read('other')


if __name__ == '__main__':
    unittest.main()
