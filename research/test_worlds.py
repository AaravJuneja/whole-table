import contextlib
from datetime import date
import io
import json
from os import environ
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np
from threadpoolctl import threadpool_limits

from model.inputs import Fixture
from research import fast_forecasts, worlds
from research.test_europe import TIERS, season


ONE_THREAD = dict.fromkeys(worlds.THREADS, '1')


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
            self.save(n, claim=[(1, 0), (2, 3), (2, 0)])
        found = self.judge()
        self.assertEqual((found['claims'], found['wrong'], found['close_claims'], found['close_wrong'], found['passed']), (300, 200, 100, 0, True))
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
        self.assertAlmostEqual(found['coverage_bound'], .98 - 1.645 * np.std([1] * 98 + [0] * 2, ddof=1) / 10)
        self.assertAlmostEqual(found['lowest_pair'], .98)
        self.assertEqual(found['wrong_bound'], 3 / 98)
        self.save(99)
        found = self.judge()
        self.assertEqual((found['lost'], found['coverage'], found['passed']), (1, .99, True))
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

    def test_a_closed_scenario_with_one_wrong_world_fails(self):
        self.save(0, claim=[(0, 1)])
        kept = worlds.close(self.folder, self.made, missing=True)
        found = worlds.judge(kept, self.made, 1)
        self.assertEqual((found['lost'], found['coverage'], found['close_wrong'], found['wrong_rate'], found['wrong_bound']), (99, .01, 1, 1., 1.))
        self.assertEqual(found['limits'], dict(coverage=False, floor=False, claims=False, failures=False))
        self.assertFalse(found['passed'])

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


@mock.patch.dict(environ, ONE_THREAD)
class WorldTests(unittest.TestCase):
    def test_a_world_is_judged_under_both_effects(self):
        x, wide = np.zeros(12), np.eye(12)
        held = [], {}, x, wide, wide, {}
        fitted, larger = np.ones((2, 9)), np.zeros((2, 9))
        verdict = lambda *runs: dict(share=np.full((2, 9), len(runs)), gap=np.full((2, 9, 9), len(runs)), ahead=np.full((9, 9), len(runs)))
        with (mock.patch.object(worlds.known, 'invent', return_value=([(None, 0, None)], np.zeros(9), np.zeros(9))),
              mock.patch.object(worlds.known, 'figures', return_value=(fitted, fitted, x, {'E0': .5})) as figures,
              mock.patch.object(worlds.known, 'compare', return_value=(larger, larger, {})) as compare, mock.patch.object(worlds.known, 'verdict', side_effect=verdict) as both):
            found = worlds.world(held, 1, 0, 7, fast=True)
        self.assertEqual([len(call.args) for call in both.call_args_list], [2, 1])
        self.assertIs(both.call_args_list[0].args[0], fitted)
        self.assertIs(both.call_args_list[0].args[1], larger)
        self.assertIs(both.call_args_list[1].args[0], fitted)
        self.assertAlmostEqual(compare.call_args.kwargs['effect'] * worlds.known.ELO, 50)
        self.assertEqual(compare.call_args.kwargs['spreads'], {'E0': .5})
        self.assertIs(compare.call_args.kwargs['cover'], figures.call_args.kwargs['cover'])
        self.assertAlmostEqual(found['effect'], worlds.known.ELO * np.exp(worlds.PRIOR_LOCATION[4]))
        self.assertEqual((found['share_range'][0][0], found['gap'][0][0][0], found['ahead'][0][0], found['alone'][0][0]), (2, 2, 2, 1))

    def test_the_scenario_is_part_of_the_seed(self):
        eye = np.eye(12)
        given = [], {}, np.zeros(12), eye, eye, {}
        with (mock.patch.object(worlds, 'trouble', return_value=({}, None)),
              mock.patch.object(worlds.known, 'invent', side_effect=RuntimeError('Stop after the draw')) as invent):
            for scenario in (1, 2, 1):
                with self.assertRaisesRegex(RuntimeError, 'Stop after the draw'):
                    worlds.world(given, scenario, 0, 7, fast=True)
        first, second, repeated = [call.args[3] for call in invent.call_args_list]
        np.testing.assert_array_equal(first, repeated)
        self.assertFalse(np.array_equal(first, second))

    def test_fast_world_matches_scipy_and_retries_from_the_same_seed(self):
        rng = np.random.default_rng(2)
        rows = [r for year in (2001, 2002, 2003) for r in season(year, rng)]
        eye = np.eye(12)
        given = rows, TIERS, np.zeros(12), .13 * eye, .05**2 * eye, {}
        made = dict(input='abc', seed=7, versions={'numpy': 'test'})
        with mock.patch.object(worlds, 'OURS', tuple(TIERS)):
            before = worlds.world(given, 1, 0, made['seed'], fast=False)
            after = worlds.world(given, 1, 0, made['seed'], fast=True)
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
            self.assertEqual(saved, before | dict(scenario=1, world=0, made=made, cholmod_error='ArithmeticError: Bad factor'))

    def test_a_scipy_failure_is_saved_after_a_fast_failure(self):
        made = dict(input='abc', seed=7, versions={})
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'read'), mock.patch.object(worlds, 'versions', return_value={}),
              mock.patch.object(worlds, 'world', side_effect=[ArithmeticError('Bad factor'), ValueError('Reference failed')]) as fit,
              contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
            worlds.run(Path(home), made, 1, 0, 0)
            saved = json.loads((Path(home) / '1-0.json').read_text())
        self.assertEqual(saved, dict(scenario=1, world=0, made=made, solver='scipy', error='Reference failed', cholmod_error='ArithmeticError: Bad factor'))
        self.assertEqual([call.kwargs['fast'] for call in fit.call_args_list], [True, False])

    def test_non_finite_draws_retry_and_non_finite_ranges_fail(self):
        eye, draws = np.eye(12), np.ones((2, 9))
        given = [], {}, np.zeros(12), eye, eye, {}
        made = dict(input='abc', seed=7, versions={})
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'read', return_value=given),
              mock.patch.object(worlds, 'versions', return_value={}),
              mock.patch.object(worlds.known, 'invent', return_value=([(None, 0, None)], np.zeros(9), np.zeros(9))),
              mock.patch.object(worlds.known, 'figures', side_effect=[(draws, draws * np.nan, given[2], {}), (draws, draws, given[2], {})]) as fit,
              mock.patch.object(worlds.known, 'compare', return_value=(draws, draws, {})),
              mock.patch.object(worlds.known, 'verdict', return_value=dict(share=draws, ahead=draws, gap=draws * np.nan)),
              contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
            worlds.run(Path(home), made, 1, 0, 0)
            saved = json.loads((Path(home) / '1-0.json').read_text())
        self.assertEqual([call.kwargs['fast'] for call in fit.call_args_list], [True, False])
        self.assertEqual((saved['solver'], saved['cholmod_error'], saved['error']),
                         ('scipy', 'ArithmeticError: Non-finite world draws', 'Non-finite world results'))

    def test_other_errors_stop_without_a_retry_or_world_row(self):
        made = dict(input='abc', seed=7, versions={})
        for error in (TypeError('Bug'), ValueError('Invalid fast input'), subprocess.CalledProcessError(1, 'gcc')):
            with (self.subTest(error=type(error)), tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'read'),
                  mock.patch.object(worlds, 'versions', return_value={}), mock.patch.object(worlds, 'world', side_effect=error) as fit,
                  self.assertRaises(type(error))):
                try:
                    worlds.run(Path(home), made, 1, 0, 0)
                finally:
                    fit.assert_called_once()
                    self.assertFalse((Path(home) / '1-0.json').exists())

    def test_a_bug_in_the_scipy_path_stops_too(self):
        made = dict(input='abc', seed=7, versions={})
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'read'), mock.patch.object(worlds, 'versions', return_value={}),
              mock.patch.object(worlds, 'world', side_effect=[ArithmeticError('Bad factor'), TypeError('Bug')]), contextlib.redirect_stderr(io.StringIO())):
            with self.assertRaisesRegex(TypeError, 'Bug'):
                worlds.run(Path(home), made, 1, 0, 0)
            self.assertFalse((Path(home) / '1-0.json').exists())

    def test_world_lock_skips_a_fit_until_the_holder_exits(self):
        made = dict(input='abc', seed=7, versions={})
        code = 'import fcntl, sys\nwith open(sys.argv[1], "a") as f:\n fcntl.flock(f, fcntl.LOCK_EX)\n print("locked", flush=True)\n sys.stdin.read()'
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'read'), mock.patch.object(worlds, 'versions', return_value={}),
              mock.patch.object(worlds, 'world', return_value={'solver': 'cholmod'}) as fit, contextlib.redirect_stdout(io.StringIO())):
            folder = Path(home)
            with subprocess.Popen([sys.executable, '-c', code, str(folder / '1-0.lock')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as holder:
                self.assertEqual(holder.stdout.readline(), 'locked\n')
                try:
                    worlds.run(folder, made, 1, 0, 0)
                    fit.assert_not_called()
                finally:
                    holder.kill()
                    holder.wait()
            worlds.run(folder, made, 1, 0, 0)
            path = folder / '1-0.json'
            saved = path.read_bytes()
            worlds.save(folder, path, dict(solver='scipy'))
            worlds.run(folder, made, 1, 0, 0)
            fit.assert_called_once()
            self.assertEqual(path.read_bytes(), saved)


@mock.patch.dict(environ, ONE_THREAD)
class PlanTests(unittest.TestCase):
    def command(self, *words):
        with mock.patch('sys.argv', ['worlds', *words]), contextlib.redirect_stdout(io.StringIO()):
            worlds.main()

    def test_a_counted_run_needs_its_published_plan_and_a_pilot_its_own_seed(self):
        made = dict(commit='abc', input='def', seed=7, worlds=[200, 200, 100])
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'HOME', Path(home)), mock.patch.object(worlds, 'commit', return_value='abc'),
              mock.patch.object(worlds, 'plan', side_effect=lambda seed, planned: made | dict(seed=seed, worlds=list(planned))), mock.patch.object(worlds, 'run') as run,
              mock.patch.object(worlds, 'published', side_effect=ValueError('Publish')) as published):
            self.command('plan', '7')
            with self.assertRaisesRegex(ValueError, 'publish'):
                self.command('run', '7', '1', '0', '3')
            published.assert_called_once_with(worlds.token(made))
            for wrong in (('run', '2026122804', '1', '0', '3'), ('run', '7', '1', '0', '3', '--pilot')):
                with self.assertRaisesRegex(ValueError, 'pilot seed'):
                    self.command(*wrong)
            run.assert_not_called()
            self.command('plan', '2026122804', '--pilot')
            self.command('run', '2026122804', '1', '0', '3', '--pilot')
            tried = made | dict(seed=2026122804, worlds=[20, 20, 4])
            run.assert_called_once_with(worlds.HOME / worlds.token(tried)[:12], tried, 1, 0, 3)

    def test_a_counted_run_is_closed_before_anyone_sees_a_result(self):
        made = dict(commit='abc', input='def', seed=7, worlds=[1, 1, 1], versions={})
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'HOME', Path(home)), mock.patch.object(worlds, 'COUNTED', (1, 1, 1)),
              mock.patch.object(worlds, 'commit', return_value='abc'), mock.patch.object(worlds, 'plan', return_value=made),
              mock.patch.object(worlds, 'published') as published, mock.patch.object(worlds, 'judge', return_value={}) as judge,
              mock.patch.object(worlds, 'read'), mock.patch.object(worlds, 'versions', return_value={}), mock.patch.object(worlds, 'world', return_value={})):
            self.command('plan', '7')
            for k in '12':
                self.command('run', '7', k, '0', '0')
            with self.assertRaisesRegex(ValueError, '1 worlds have not run'):
                self.command('judge', '7')
            judge.assert_not_called()
            for step in (('run', '7', '3', '0', '0'), ('judge', '7', '--missing')):
                with mock.patch.object(worlds, 'commit', return_value='other'), self.assertRaisesRegex(ValueError, 'commit changed'):
                    self.command(*step)
            with mock.patch.object(worlds, 'versions', side_effect=AssertionError('Different solver versions')):
                self.command('judge', '7', '--missing')
                self.command('judge', '7')
            self.assertEqual(published.call_args, mock.call(worlds.token(made)))
            with self.assertRaisesRegex(ValueError, 'closed'):
                self.command('run', '7', '3', '0', '0')
            folder, = Path(home).iterdir()
            self.assertEqual(json.loads((folder / 'plan.json').read_text()), made)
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
            (folder / 'plan.json').write_text(json.dumps(made | dict(versions={'numpy': 'changed'})))
            with self.assertRaisesRegex(ValueError, 'saved plan changed'):
                self.command('judge', '7')

    def test_worlds_use_the_input_that_was_hashed(self):
        with tempfile.NamedTemporaryFile('w') as file, mock.patch.object(worlds, 'INPUT', Path(file.name)), self.assertRaisesRegex(RuntimeError, 'input changed'):
            worlds.read('other')

    def test_versions_bind_the_plan_and_a_mismatch_refuses_to_run(self):
        with (tempfile.NamedTemporaryFile('w') as file, mock.patch.object(worlds, 'INPUT', Path(file.name)),
              mock.patch.object(worlds, 'commit', return_value='abc'), mock.patch.object(worlds, 'versions', side_effect=[{'numpy': '1'}, {'numpy': '2'}])):
            made, changed = (worlds.plan(7, worlds.COUNTED) for _ in range(2))
        self.assertEqual(made['versions'], {'numpy': '1'})
        self.assertNotEqual(worlds.token(made), worlds.token(changed))
        with (mock.patch.object(worlds, 'versions', return_value=changed['versions']), mock.patch.object(worlds, 'read') as read,
              self.assertRaisesRegex(ValueError, 'versions changed')):
            worlds.run(Path('unused'), made, 1, 0, 0)
        read.assert_not_called()

    def test_a_plan_refuses_uncommitted_code(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.object(worlds, 'ROOT', Path(home)):
            subprocess.run(['git', 'init', '--quiet', home], check=True)
            (Path(home) / 'worlds.py').write_text('uncommitted')
            with self.assertRaisesRegex(ValueError, 'Commit the code first'):
                worlds.plan(7, worlds.COUNTED)

    def test_versions_name_every_solver_and_refuse_more_than_one_thread(self):
        with threadpool_limits(1):
            found = worlds.versions()
        self.assertEqual(found.keys(), {'python', 'numpy', 'scipy', 'scikit_sparse', 'suitesparse', 'blas', 'gcc'})
        self.assertTrue(found['blas'] and all(lib.get('threads', 1) == 1 for lib in found['blas'].values()))
        for name in worlds.THREADS:
            for value in ('2', None):
                with self.subTest(name=name, value=value), mock.patch.dict(environ), self.assertRaisesRegex(ValueError, name):
                    environ.pop(name)
                    environ.update({name: value} if value else {})
                    worlds.versions()
        busy = [dict(user_api='blas', filepath='/lib/libbusy.so', version='1', num_threads=2)]
        with mock.patch('threadpoolctl.threadpool_info', return_value=busy), self.assertRaisesRegex(ValueError, 'libbusy'):
            worlds.versions()


if __name__ == '__main__':
    unittest.main()
