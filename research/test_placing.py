import contextlib
from datetime import date, timedelta
import fcntl
from hashlib import sha256
import io
import json
from os import environ
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from scipy import sparse
from scipy.special import expit

from model.inputs import Fixture
from research import placing
from research.domestic import likelihood
from research.europe import Europe
from research.known import ELO, compare, members
from research.test_europe import TIERS, season
from research.weekly import probabilities
from research.worlds import THREADS


OURS = 'A1', 'A2', 'B1'


def slope(net, x, z):
    """The gradient of the log density at `z`, from the original solver's matrices."""
    u, v, w, left, right, q, target, _ = likelihood(net, x)
    return u.T @ expit(-(u @ z + left)) + v.T @ expit(-(v @ z + right)) + w.T @ (1 / np.expm1(w @ z)) - q.T @ (q @ z - target)


class PlacingTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(1)
        self.rows = [r for y in (2001, 2002, 2003) for r in season(y, rng)]
        cups = []
        for y in (2001, 2002, 2003):
            for i in range(6):
                f = Fixture(y, date(y, 9, 3 + 7 * (i // 2)), 'FA Cup', '', f'AAA:A1{i}', f'AAA:A2{i}', 'A1', 'A2', 'nominal', 'main')
                cups.append((f, int(rng.integers(-1, 3)), None))
        self.rows = sorted(self.rows + cups, key=lambda r: (r[0].day, r[0].key))
        self.members, self.x = members(self.rows), np.zeros(12)
        self.net = self.build(self.rows)

    def build(self, rows):
        return placing.Shifted(rows, [], self.members, 2003, TIERS, {})

    def test_strength_is_the_average_club_against_the_other_divisions(self):
        z = np.random.default_rng(2).standard_normal(len(self.net.index))
        club = lambda d, i: z[self.net.index['club', 2003, f'{d[0]}AA:{d}{i}']] + .5 * z[self.net.index['drift', 2003, f'{d[0]}AA:{d}{i}']]
        mean = {d: np.mean([club(d, i) for i in range(6)]) for d in OURS}
        expected = [ELO * (mean[d] - np.mean([mean[o] for o in OURS if o != d])) for d in OURS]
        np.testing.assert_allclose(placing.strengths(self.net, OURS) @ z, expected)

    def test_a_shift_moves_only_the_first_level_of_its_division(self):
        moved = self.build(self.rows)
        moved.shifts = {'B1': 1.}
        change = moved.prior(self.x)[1] - self.net.prior(self.x)[1]
        self.assertEqual({k: change[i] for k, i in self.net.index.items() if change[i]}, {('division', 2001, 'B1'): 1.})

    def test_a_higher_start_raises_a_division_a_little(self):
        full = placing.estimate(self.net, OURS, self.x)
        found = placing.starting(self.build, self.rows, OURS, self.x, full)
        for d in OURS:
            self.assertTrue(0 < found[d, 1] < placing.SHIFT and -placing.SHIFT < found[d, -1] < 0)

    def test_removing_evidence_drops_the_right_matches(self):
        full = placing.estimate(self.net, OURS, self.x)
        ledger, found = placing.removed(self.build, self.rows, OURS, self.x, full)
        keep = [r for r in self.rows if r[0].competition != 'FA Cup']
        value, variance = placing.estimate(self.build(keep), OURS, self.x)
        np.testing.assert_allclose(found['all-cups'][0], value - full[0])
        np.testing.assert_allclose(found['all-cups'][1], variance - full[1])
        self.assertEqual(ledger['cuts']['all-cups']['dropped_matches'], 18)

    def test_samples_follow_the_exact_model(self):
        rows = [r for r in self.rows if r[0].season == 2001]
        net = Europe(rows, [], members(rows), 2001, TIERS)
        drawn, taken, center = placing.sample(net, self.x, sparse.identity(len(net.index), format='csr'), np.random.default_rng(3), 4000)
        self.assertGreater(taken, .8)
        # At the exact distribution the slope averages zero, and state times slope averages minus one.
        slopes = np.array([slope(net, self.x, z) for z in drawn])
        away = drawn - drawn.mean(0)
        self.assertLess(abs(slopes.mean(0) / slopes.std(0)).max(), 5 / np.sqrt(len(slopes)))
        np.testing.assert_allclose((away * slopes).mean(0), -1, atol=.2)
        # The normal approximation alone fails the same test.
        self.assertGreater(abs((drawn.mean(0) - center) / drawn.std(0)).max(), .1)

    def test_the_exact_comparison_agrees_with_the_method_on_easy_data(self):
        cover = .01 * np.eye(12)
        found, taken = placing.exact(self.rows, OURS, TIERS, self.x, cover, {}, np.random.default_rng(4), points=40, draws=50)
        self.assertEqual(found.shape, (40, 50, 3))
        self.assertEqual(taken.shape, (40,))
        self.assertGreater(taken.mean(), .8)
        usual = compare(self.rows, OURS, TIERS, self.x, np.random.default_rng(5), spreads={}, cover=cover, draws=4000, fast=True)[0]
        np.testing.assert_allclose(found.mean((0, 1)), usual.mean(0), atol=.015)
        np.testing.assert_allclose(found.std((0, 1)), usual.std(0), rtol=.15)

    def test_second_tier_forecasts_never_see_their_own_week(self):
        def run(rows):
            return placing.second_tiers(rows, {'A2': 'A1'}, TIERS, self.x, {}, np.random.default_rng(6))['A2']
        first = run(self.rows)
        self.assertEqual(first['matches'], 18)
        cups = [(f, g) for f, g, _ in self.rows if f.competition == 'FA Cup']
        self.assertEqual(first['points'], sum(.5 - .5 * np.sign(g) for _, g in cups))
        last = max(f.day for f, _ in cups)
        flipped = [(f, -3, s) if f.day >= last else (f, g, s) for f, g, s in self.rows]
        second = run(flipped)
        self.assertEqual((second['forecast'], second['variance']), (first['forecast'], first['variance']))
        self.assertGreaterEqual(second['points'], first['points'])

    def test_a_whole_season_runs_and_can_be_saved(self):
        small = lambda *args, **options: exact(*args, **options, points=8, draws=5)
        exact = placing.exact
        with mock.patch.object(placing, 'OURS', OURS), mock.patch.object(placing, 'PAIRS', {'A2': 'A1'}), mock.patch.object(placing, 'exact', small):
            found = placing.run(self.rows, TIERS, .01 * np.eye(12), 7, 2003)
        saved = json.loads(json.dumps(placing.plain(found), allow_nan=False))
        self.assertEqual(saved['limits'].keys(), set(OURS))
        self.assertEqual(saved['checks_passed'], all(all(v.values()) for v in saved['limits'].values()))
        self.assertAlmostEqual(sum(saved['usual']['share']), 150)
        self.assertEqual(saved['starting'].keys(), {f'{d}|{s}' for d in OURS for s in (1, -1)})

    def result(self, **changes):
        n = len(OURS)
        cuts = {f'cut:club:{d}': dict(label=f'{d} most linked clubs', direct_after_cut={o: dict(matches=3) for o in OURS}) for d in OURS}
        return dict(ledger=dict(divisions={d: {} for d in OURS}, cuts=cuts), removed=dict(cut=(np.zeros(n), np.ones(n))),
                    differences=dict(share=np.zeros(n), ends=np.zeros(n), places=np.zeros(n), claims=np.zeros(n, bool)),
                    second_tiers=dict(A2=dict(matches=4, z=2.24)), accepted=np.ones((2, 400)), starting={(d, s): 25. * s for d in OURS for s in (1, -1)}) | changes

    def test_each_limit_stops_only_its_division(self):
        broken = lambda key, value: dict(share=np.zeros(3), ends=np.zeros(3), places=np.zeros(3), claims=np.zeros(3, bool)) | {key: np.array(value)}
        cases = {
            'start': dict(starting={(d, s): (25.1 if d == 'A1' else 25) * s for d in OURS for s in (1, -1)}),
            'evidence': dict(removed=dict(cut=(np.array([-15.1, 15., 30]), np.array([21., 1, 100])))),
            'share': dict(differences=broken('share', [.76, .75, 0])),
            'ends': dict(differences=broken('ends', [1.51, 1.5, 0])),
            'places': dict(differences=broken('places', [2, 1, 0])),
            'claims': dict(differences=broken('claims', [True, False, False])),
        }
        with mock.patch.object(placing, 'OURS', OURS):
            self.assertTrue(all(all(v.values()) for v in placing.limits(self.result()).values()))
            for name, change in cases.items():
                with self.subTest(name=name):
                    failed = {(d, k) for d, row in placing.limits(self.result(**change)).items() for k, v in row.items() if not v}
                    self.assertEqual(failed, {('A1', name)})
            for z, matches in ((-2.25, 4), (None, 0)):
                found = placing.limits(self.result(second_tiers=dict(A2=dict(matches=matches, z=z))))
                self.assertEqual({(d, k) for d, row in found.items() for k, v in row.items() if not v}, {('A2', 'cups')})
            few = self.result()
            few['ledger']['cuts']['cut:club:B1']['direct_after_cut']['B1']['matches'] = 0
            self.assertEqual({(d, k) for d, row in placing.limits(few).items() for k, v in row.items() if not v}, {('B1', 'direct')})

    def test_both_uefa_assumptions_must_pass_when_checked_separately(self):
        accepted = np.vstack([np.full(400, .75), np.full(400, .90)])
        with mock.patch.object(placing, 'OURS', OURS):
            result = self.result(accepted=accepted)
            self.assertTrue(all(row['sampler'] for row in placing.limits(result).values()))
            self.assertTrue(all(not row['sampler'] for row in placing.limits(result, separate_sampler=True).values()))
            accepted[:] = .9
            accepted[0, :5] = .2
            self.assertTrue(all(not row['sampler'] for row in placing.limits(result, separate_sampler=True).values()))
            accepted[0, 4] = .9
            self.assertTrue(all(row['sampler'] for row in placing.limits(result, separate_sampler=True).values()))

    def test_differences_ignore_claims_near_the_line(self):
        rng = np.random.default_rng(8)
        draws = rng.normal([.5, .52, .6], .02, (4000, 3))
        first = placing.summary(draws, draws)
        np.testing.assert_allclose(first['range'], 100 * np.quantile(draws, (.05, .95), axis=0))
        same = placing.differences(first, first)
        self.assertEqual((same['share'].max(), same['ends'].max(), same['places'].max(), same['claims'].any()), (0, 0, 0, False))
        usual, exact = dict(first), dict(first)
        for true, differs in ((.976, True), (.974, False)):
            usual['ahead'], exact['ahead'] = np.zeros((3, 3)), np.zeros((3, 3))
            exact['ahead'][2, 0] = true
            np.testing.assert_array_equal(placing.differences(usual, exact)['claims'], [False, False, differs])

    def test_a_second_tier_forecast_is_the_weekly_forecast_with_its_own_luck(self):
        cups = [r for r in self.rows if r[0].competition == 'FA Cup']
        last = cups[-1]
        rows = [r for r in self.rows if r[0].competition != 'FA Cup'] + [last]
        found = placing.second_tiers(rows, {'A2': 'A1'}, TIERS, self.x, {}, np.random.default_rng(1), draws=200000)['A2']
        start = last[0].day.replace(month=7, day=1)
        update = start + (last[0].day - start) // timedelta(7) * timedelta(7)
        net = Europe([r for r in rows if r[0].day < update], [last[0]], self.members, 2003, TIERS, {})
        home, draw, away = probabilities(net, self.x)[0]
        mean = away + draw / 2   # the second tier is away
        self.assertAlmostEqual(found['forecast'], mean, delta=.003)
        self.assertAlmostEqual(found['variance'], away + draw / 4 - mean**2, delta=.003)

    def fake_run(self, **changes):
        """A run whose comparison and exact draws are given."""
        rng = np.random.default_rng(1)
        one, two = (rng.normal(m, .01, (64, 10, 3)) for m in ([.6, .5, .4], [.4, .5, .6]))
        seen = []

        def exact(*args, effect):
            seen.append(effect)
            return (one if effect is None else two), np.ones(64)

        given = dict(OURS=OURS, PAIRS={'A2': 'A1'}, DRAWS=640, exact=exact, figures=mock.Mock(return_value=(one.reshape(-1, 3), None, self.x, {})),
                     compare=mock.Mock(return_value=(two.reshape(-1, 3),))) | changes
        with contextlib.ExitStack() as stack:
            for name, value in given.items():
                stack.enter_context(mock.patch.object(placing, name, value))
            return placing.run(self.rows, TIERS, np.eye(12), 7, 2003), given, seen, one

    def test_a_run_uses_both_effects_in_order(self):
        found, given, seen, one = self.fake_run()
        self.assertIsNone(seen[0])
        self.assertAlmostEqual(seen[1] * ELO, 50)
        self.assertAlmostEqual(given['compare'].call_args.kwargs['effect'] * ELO, 50)
        self.assertEqual({given[c].call_args.kwargs[k] for c in ('figures', 'compare') for k in ('points', 'draws')}, {64, 640})
        self.assertEqual(placing.DRAWS, 19968)
        np.testing.assert_array_equal(given['figures'].call_args.kwargs['start'], np.zeros(12))
        for c in ('figures', 'compare'):
            np.testing.assert_array_equal(given[c].call_args.kwargs['cover'], np.eye(12))
        self.assertIs(given['compare'].call_args.kwargs['spreads'], given['figures'].return_value[3])
        for side in ('usual', 'exact'):
            np.testing.assert_allclose(found[side]['share'], 100 * one.mean((0, 1)))
            np.testing.assert_array_equal(found[side]['places'], [[1, 2, 1], [3, 2, 3]])
        self.assertEqual(found['checks_passed'], all(all(v.values()) for v in found['limits'].values()))

    def test_the_comparison_and_the_exact_draws_are_not_swapped(self):
        other = np.random.default_rng(2).normal([.7, .4, .3], .01, (64, 10, 3))
        found, *_, one = self.fake_run(exact=lambda *args, effect: (other, np.ones(64)))
        np.testing.assert_allclose(found['usual']['share'], 100 * one.mean((0, 1)))
        np.testing.assert_allclose(found['exact']['share'], 100 * other.mean((0, 1)))

    def test_one_failing_division_stops_the_season(self):
        row = dict(start=True)
        self.assertFalse(self.fake_run(limits=lambda _, **options: {'A1': row, 'A2': row, 'B1': dict(start=False)})[0]['checks_passed'])
        self.assertTrue(self.fake_run(limits=lambda _, **options: {'A1': row, 'A2': row, 'B1': row})[0]['checks_passed'])

    def test_luck_comes_from_whole_pairs_of_settings(self):
        rng = np.random.default_rng(5)
        level = rng.normal(0, .02, (20, 1, 3))
        opposite = np.concatenate([level, -level]) + .5
        self.assertLess(placing.precision([opposite + np.zeros((40, 5, 3))] * 2, rng)['share'].max(), 1e-9)
        shared = np.concatenate([level, level]) + .5 + np.zeros((40, 5, 3))
        np.testing.assert_allclose(placing.precision([shared] * 2, rng, 2000)['share'], 100 * level.std((0, 1)) / 20**.5, rtol=.1)

    def test_a_window_is_five_seasons_ending_with_the_one_ranked(self):
        body = json.dumps(dict(matches=[[y, f'{y}-09-01', 'E0', '', 'ENG:a', 'ENG:b', 'E0', 'E0', 'nominal', 'main', 1, None] for y in range(2019, 2027)],
                               tiers={}, settings=[], cover=[], centers={})).encode()
        with tempfile.NamedTemporaryFile() as file, mock.patch.object(placing, 'INPUT', Path(file.name)):
            Path(file.name).write_bytes(body)
            rows = placing.read(sha256(body).hexdigest(), 2025)[0]
        self.assertEqual([r[0].season for r in rows], [2021, 2022, 2023, 2024, 2025])

    def test_a_season_needs_the_published_plan_and_runs_once(self):
        def command(*words):
            with mock.patch('sys.argv', ['placing', *words]), contextlib.redirect_stdout(io.StringIO()):
                placing.main()
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(placing, 'HOME', Path(home)), mock.patch.object(placing, 'INPUT', Path(__file__)),
              mock.patch.object(placing, 'commit', return_value='abc'), mock.patch.object(placing, 'versions', return_value={}), mock.patch.object(placing, 'read', return_value=(None,) * 5),
              mock.patch.object(placing, 'published', side_effect=ValueError('Publish')) as published,
              mock.patch.object(placing, 'run', return_value=dict(season=2024, limits={}, checks_passed=True)) as run):
            command('plan', '7')
            with self.assertRaisesRegex(ValueError, 'Publish'):
                command('run', '7', '2024')
            run.assert_not_called()
            published.side_effect = None
            with self.assertRaisesRegex(ValueError, 'Not a season'):
                command('run', '7', '2023')
            command('run', '7', '2024')
            with self.assertRaisesRegex(ValueError, 'already'):
                command('run', '7', '2024')
            run.assert_called_once()
            with self.assertRaisesRegex(ValueError, 'invented seasons'):
                command('run', '7', '2025')
            run.assert_called_once()
            run.side_effect = ArithmeticError('Bad fit')
            with mock.patch.object(placing, 'tried', return_value=dict(passed=True)):
                command('run', '7', '2025')
                with self.assertRaisesRegex(ValueError, 'already'):
                    command('run', '7', '2025')
            saved, = Path(home).glob('*/2025.json')
            self.assertEqual({k: v for k, v in json.loads(saved.read_text()).items() if k != 'made'}, dict(error='Bad fit', checks_passed=False))

    def test_importing_the_program_keeps_one_thread(self):
        subprocess.run([sys.executable, '-c', 'from research import placing; placing.versions()'], check=True, capture_output=True,
                       cwd=Path(placing.__file__).parents[1], env={**environ, **dict.fromkeys(THREADS, '1')})

    def test_a_changed_input_stops(self):
        with mock.patch.object(placing, 'INPUT', Path(__file__)), self.assertRaisesRegex(RuntimeError, 'changed'):
            placing.read('another', 2025)

    def test_draws_that_are_not_numbers_stop(self):
        with self.assertRaisesRegex(ArithmeticError, 'Non-finite'):
            self.fake_run(compare=mock.Mock(return_value=(np.full((640, 3), np.nan),)))

    def test_invented_seasons_are_saved_once_for_their_own_schedule(self):
        def command(*words):
            with mock.patch('sys.argv', ['placing', *words]), contextlib.redirect_stdout(io.StringIO()) as out:
                placing.main()
            return out.getvalue()
        with (tempfile.TemporaryDirectory() as home, mock.patch.object(placing, 'HOME', Path(home)), mock.patch.object(placing, 'INPUT', Path(__file__)),
              mock.patch.object(placing, 'commit', return_value='abc'), mock.patch.object(placing, 'versions', return_value={}), mock.patch.object(placing, 'read', return_value=(None,) * 5),
              mock.patch.object(placing, 'OURS', OURS), mock.patch.object(placing, 'attempt', side_effect=self.invented() + [ArithmeticError('Bad fit')]) as attempt):
            command('plan', '7')
            command('try', '7', '2025', '0', '59')
            self.assertFalse(json.loads(command('tried', '7', '2025'))['passed'])
            command('try', '7', '2025', '59', '60')
            self.assertTrue(json.loads(command('tried', '7', '2025'))['passed'])
            self.assertEqual([c.args[-3:] for c in attempt.call_args_list], [(7, 2025, n) for n in range(60)])
            command('try', '7', '2026', '0', '1')
            self.assertEqual(json.loads(command('tried', '7', '2026')), dict(seasons=1, lost=['Bad fit'], passed=False))
            folder, = (p for p in Path(home).iterdir() if p.is_dir())
            with (folder / '2026-1.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                with self.assertRaises(BlockingIOError):
                    command('try', '7', '2026', '1', '2')

    def test_places_count_from_the_strongest(self):
        draws = np.random.default_rng(9).normal([.6, .5, .4], .001, (100, 3))
        np.testing.assert_array_equal(placing.summary(draws, draws)['places'], [[1, 2, 3], [1, 2, 3]])

    def test_a_stuck_sampler_fails(self):
        with mock.patch.object(placing, 'OURS', OURS):
            few, many = np.ones((2, 400)), np.ones((2, 400))
            few[0, :8], many[0, :9] = 0, 0
            for accepted, passed in ((few, True), (many, False), (np.full((2, 400), .79), False)):
                self.assertEqual({row['sampler'] for row in placing.limits(self.result(accepted=accepted)).values()}, {passed})

    def test_an_invented_season_hides_every_real_result_and_runs_the_real_comparison(self):
        seen = []
        flat = np.random.default_rng(1).random((64, 10, 3))

        def invent(rows, *args):
            seen.append(rows)
            return ['invented'], np.full(3, .5), np.zeros(3)

        with (mock.patch.object(placing, 'invent', invent), mock.patch.object(placing, 'comparison', return_value=([flat, flat], None, None)) as comparison):
            found = placing.attempt(self.rows, TIERS, np.zeros(12), np.eye(12), None, 7, 2003, 5)
        self.assertEqual(({g for _, g, _ in seen[0]}, {s for *_, s in seen[0]}), ({0}, {None, 0.}))
        self.assertEqual([f for f, *_ in seen[0]], [f for f, *_ in self.rows])
        self.assertEqual(comparison.call_args.args[0], ['invented'])
        self.assertEqual(found.keys(), {'share', 'means', 'range', 'gap', 'ahead'})
        draws = []
        with mock.patch.object(placing, 'invent', lambda rows, ours, tiers, x, *rest: draws.append(x) or 1 / 0):
            for year, number in ((2025, 0), (2025, 1), (2026, 0)):
                with self.assertRaises(ZeroDivisionError):
                    placing.attempt(self.rows, TIERS, np.zeros(12), np.eye(12), None, 7, year, number)
        self.assertEqual(len({x[0] for x in draws}), 3)

    def invented(self, wrong=0, uncovered=0, lost=0):
        """Three divisions in 60 seasons, the first two close together and the second truly better."""
        share, found = np.array([.5, .51, .7]), []
        for n in range(placing.TRIES):
            gap = share[:, None] - share
            ahead = np.zeros((3, 3))
            ahead[0, 1] = .955 if n < wrong else 0
            ends = [share - .1, share + .1] if n >= uncovered else [share + .1, share + .2]
            found.append(dict(share=share, means=[0, 10, 200], range=ends, gap=[gap - .1, gap + .1], ahead=ahead) if n >= lost else dict(error='Bad fit'))
        return found

    def test_the_invented_seasons_can_pass_and_fail(self):
        with mock.patch.object(placing, 'OURS', OURS):
            cases = ((dict(), True), (dict(wrong=1), True), (dict(wrong=2), False), (dict(uncovered=4), True), (dict(uncovered=6), False), (dict(lost=1), False))
            for change, passed in cases:
                with self.subTest(change=change):
                    self.assertEqual(placing.tried(self.invented(**change))['passed'], passed)
            # One wrong claim keeps its own limit passed, so only the missing or failed season can stop these.
            self.assertFalse(placing.tried(self.invented(wrong=1)[:-1])['passed'])
            found = placing.tried(self.invented(wrong=2, lost=1))
            self.assertLess(found['wrong_bound'], .05)
            self.assertFalse(found['passed'])
            self.assertAlmostEqual(found['coverage'], 59 / 60)
            found = placing.tried(self.invented(lost=placing.TRIES), count_failed_divisions=True)
            self.assertFalse(found['passed'])
            self.assertEqual(found['coverage'], 0.)
            self.assertEqual(found['divisions'], dict.fromkeys(OURS, 0.))
            self.assertEqual(placing.tried(self.invented(wrong=2))['wrong'], 2)
            far = self.invented(wrong=2)
            for f in far:
                f['means'] = [0, 60, 200]
            self.assertEqual(placing.tried(far)['wrong'], 0)

    def test_an_explicit_pool_reports_the_least_covered_pairs_by_name(self):
        worlds = self.invented()
        worlds[0]['gap'][0][0, 1] = 1.
        found = placing.tried(worlds, ours=('D1', 'B1', 'T1'))
        self.assertEqual(found['lowest_pair'], 59 / 60)
        self.assertEqual(found['lowest_pairs'], [('D1', 'B1')])


if __name__ == '__main__':
    unittest.main()
