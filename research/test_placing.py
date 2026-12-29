from datetime import date
import json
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
        self.assertGreater(taken, .7)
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
            found = placing.run(self.rows, TIERS, self.x, .1 * np.eye(12), .01 * np.eye(12), 7, 2003)
        saved = json.loads(json.dumps(placing.plain(found), allow_nan=False))
        self.assertEqual(saved['limits'].keys(), set(OURS))
        self.assertEqual(saved['passed'], all(all(v.values()) for v in saved['limits'].values()))
        self.assertAlmostEqual(sum(saved['usual']['share']), 150)
        self.assertEqual(saved['starting'].keys(), {f'{d}|{s}' for d in OURS for s in (1, -1)})

    def result(self, **changes):
        n = len(OURS)
        cuts = {f'cut:club:{d}': dict(label=f'{d} most linked clubs', direct_after_cut={o: dict(matches=3) for o in OURS}) for d in OURS}
        return dict(ledger=dict(divisions={d: dict(direct=dict(matches=5)) for d in OURS}, cuts=cuts), removed=dict(cut=(np.zeros(n), np.ones(n))),
                    differences=dict(share=np.zeros(n), ends=np.zeros(n), places=np.zeros(n), claims=np.zeros(n, bool)),
                    second_tiers=dict(A2=dict(matches=4, z=2.24)), starting={(d, s): 25. * s for d in OURS for s in (1, -1)}) | changes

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


if __name__ == '__main__':
    unittest.main()
