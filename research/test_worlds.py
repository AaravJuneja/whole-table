import contextlib
from datetime import date
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np

from model.inputs import Fixture
from research import fast_forecasts, worlds
from research.test_europe import TIERS, season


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
            self.assertEqual(found['limits'], dict(coverage=passed, floor=True, claims=True, failures=True))
        for missed, passed in ((20, True), (21, False)):
            for n in range(100):
                self.save(n, apart=(7, 2) if n < missed else None)
            found = self.judge()
            self.assertEqual((found['coverage'], found['limits']['floor']), (1, passed))

    def test_a_pair_at_50_elo_is_not_close(self):
        for n in range(100):
            gap = np.nextafter(50., 0.) if n < 50 else 50.
            self.save(n, means=[0., gap, 100., 200., 300., 400., 500., 600., 700.], claim=[(0, 1)])
        found = self.judge()
        self.assertEqual((found['wrong'], found['close_pairs'], found['close_wrong']), (100, 50, 50))

    def test_wrong_claim_bound_passes_at_five_percent(self):
        means = [0., 9., 10., 12., 13., 14., 59., 200., 201.]
        for n in range(100):
            self.save(n, means=means, claim=[(0, 1)])
        found = self.judge()
        self.assertEqual((found['close_pairs'], found['close_wrong'], found['wrong_bound']), (2000, 100, .05))
        self.assertTrue(found['passed'])
        self.save(0, means=[0., 9., 9., *means[3:]], claim=[(0, 1)])
        found = self.judge()
        self.assertGreater(found['wrong_bound'], .05)
        self.assertEqual(found['limits'], dict(coverage=True, floor=True, claims=False, failures=True))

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
        self.assertEqual(found['lost'], 2)
        self.assertEqual(found['limits'], dict(coverage=True, floor=True, claims=True, failures=False))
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
        self.assertEqual(self.judge(), dict(worlds=100, lost=100, scipy_worlds=0, passed=False))

    def test_scipy_worlds_are_reported_without_changing_limits(self):
        for n in range(100):
            self.save(n, solver='scipy' if n < 3 else 'cholmod')
        found = self.judge()
        self.assertEqual(found['scipy_worlds'], 3)
        self.assertTrue(found['passed'])


class TroubleTests(unittest.TestCase):
    def test_scenario_two_sorts_european_clubs_and_shifts_only_newcomers_in_one_division(self):
        rows = [(Fixture(year, date(year, 9, i + 1), cup, '', home, away, d, other, 'nominal', 'main'), 0, None)
                for i, (year, cup, home, away, d, other) in enumerate([
                    (2001, 'E0', 'ENG:old', 'ENG:gone', 'E0', 'E0'),
                    (2002, 'E0', 'ENG:old', 'ENG:new', 'E0', 'E0'),
                    (2002, 'D1', 'DEU:old', 'DEU:new', 'D1', 'D1'),
                    (2002, 'Champions League', 'ENG:old', 'DEU:old', 'E0', 'D1'),
                ])]
        rng = mock.Mock()
        rng.uniform.side_effect = [np.log(.7), np.log(1.4)]
        rng.integers.return_value = 0
        rng.choice.return_value = -1
        rng.standard_normal.return_value = 0.
        spreads, change = worlds.trouble(2, rows, rng)
        self.assertEqual(spreads, {'D1': .7, 'E0': 1.4})
        self.assertEqual(rng.uniform.call_args_list, [mock.call(np.log(.7), np.log(1.4))] * 2)
        membership = worlds.known.members(rows)
        keys = [('club', 2002, club) for club in ('ENG:old', 'ENG:new', 'DEU:old', 'DEU:new')]
        outside = ('abroad', 'ENG')
        scales = np.array([.2, .3, .4, .5])
        net = SimpleNamespace(membership=membership, index=dict(zip(keys, range(4))), final_season=2002,
                              prior=lambda x: (None, None, scales))
        noise = dict(zip([*keys, outside], [-1., 1., -2., 2., .7]))
        change(net, noise, [*keys, outside], np.zeros(12))
        reordered = [1., -1., 2., -2.]
        np.testing.assert_allclose((np.array([noise[k] for k in keys]) - reordered) * scales * worlds.known.ELO,
                                   [0., -75., 0., 0.], rtol=0, atol=1e-12)
        self.assertEqual(noise[outside], .7)
        first = keys[0][0], 2001, keys[0][2]
        net.final_season = 2001
        initial = {first: .2}
        change(net, initial, [first], np.zeros(12))
        self.assertEqual(initial, {first: .2})

    def test_scenario_three_sets_only_the_english_uefa_effect(self):
        spreads, change = worlds.trouble(3, [], mock.Mock())
        self.assertEqual(spreads, {})
        scale, x = .3, np.zeros(12)
        x[4] = np.log(scale)
        net = SimpleNamespace(settings=lambda x: x)
        english, other, club = ('abroad', 'ENG'), ('abroad', 'DEU'), ('club', 2002, 'ENG:one')
        noise = {english: -2., other: 1., club: .4}
        change(net, noise, list(noise), x)
        self.assertAlmostEqual(noise[english] * scale * worlds.known.ELO, 50.)
        self.assertEqual((noise[other], noise[club]), (0., .4))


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

    def test_fast_world_matches_scipy_and_retries_from_the_same_seed(self):
        rng = np.random.default_rng(2)
        rows = [r for year in (2001, 2002, 2003) for r in season(year, rng)]
        eye = np.eye(12)
        given = rows, TIERS, np.zeros(12), .13 * eye, .05**2 * eye, {}
        made = dict(input='abc', seed=7, versions={'numpy': 'test'})
        with mock.patch.object(worlds, 'OURS', tuple(TIERS)):
            before = worlds.world(given, 1, 0, made['seed'], fast=False)
            after = worlds.world(given, 1, 0, made['seed'])
            self.assertEqual((before['solver'], after['solver']), ('scipy', 'cholmod'))
            for key in ('draw', 'share', 'means', 'ahead'):
                np.testing.assert_array_equal(before[key], after[key])
            for key in ('estimate', 'sd', 'settings', 'effect', 'share_range', 'gap', 'alone'):
                np.testing.assert_allclose(before[key], after[key], rtol=0, atol=1e-7, err_msg=key)
            self.assertEqual(before['spreads'].keys(), after['spreads'].keys())
            np.testing.assert_allclose(list(before['spreads'].values()), list(after['spreads'].values()), rtol=0, atol=1e-7)
            with (tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'read', return_value=given),
                  mock.patch.object(worlds, 'versions', return_value=made['versions']),
                  mock.patch.object(fast_forecasts.Precision, 'projected_covariance', side_effect=ArithmeticError('Bad factor')) as project,
                  contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                worlds.run(Path(home), made, 1, 0, 0)
                saved = json.loads((Path(home) / '1-0.json').read_text())
            project.assert_called_once()
            self.assertEqual(saved, before | dict(scenario=1, world=0, made=made))

    def test_a_scipy_failure_is_saved_after_a_fast_failure(self):
        made = dict(input='abc', seed=7, versions={})
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'read'), mock.patch.object(worlds, 'versions', return_value={}),
              mock.patch.object(worlds, '_world', side_effect=[ArithmeticError('Bad factor'), ValueError('Reference failed')]) as fit,
              contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
            worlds.run(Path(home), made, 1, 0, 0)
            saved = json.loads((Path(home) / '1-0.json').read_text())
        self.assertEqual(saved, dict(scenario=1, world=0, made=made, solver='scipy', error='Reference failed'))
        self.assertEqual([call.kwargs['fast'] for call in fit.call_args_list], [True, False])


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
        made = dict(commit='abc', input='def', seed=7, worlds=[1, 1, 1], versions={})
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'HOME', Path(home)), mock.patch.object(worlds, 'plan', return_value=made),
              mock.patch.object(worlds, 'published'), mock.patch.object(worlds, 'judge', return_value={}) as judge,
              mock.patch.object(worlds, 'read'), mock.patch.object(worlds, 'versions', return_value={}), mock.patch.object(worlds, 'world', return_value={})):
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

    def test_versions_bind_the_plan_and_a_mismatch_refuses_to_run(self):
        made = dict(seed=7, versions={'numpy': '1'})
        changed = made | dict(versions={'numpy': '2'})
        self.assertNotEqual(worlds.token(made), worlds.token(changed))
        with (mock.patch.object(worlds, 'versions', return_value=changed['versions']), mock.patch.object(worlds, 'read') as read,
              self.assertRaisesRegex(ValueError, 'versions changed')):
            worlds.run(Path('unused'), made, 1, 0, 0)
        read.assert_not_called()


if __name__ == '__main__':
    unittest.main()
