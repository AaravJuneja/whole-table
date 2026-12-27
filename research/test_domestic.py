from datetime import date
import json
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from scipy.special import expit

from model.inputs import Fixture, digest
from model.strength import conditional_fit
from research import fresh
from research.decision import evaluate, gaps, gains, scenarios
from research.domestic import Domestic, conditional, forecast, likelihood
from research.weekly import weekly


def match(year, day, home='A', away='B'):
    return Fixture(year, date(year, 8, day), 'E2', '', 'ENG:' + home, 'ENG:' + away, 'E2', 'E2', 'nominal', 'main')


class DomesticTests(unittest.TestCase):
    def setUp(self):
        self.train = [(match(2000, n), n - 4, .3 if n % 2 else None) for n in range(1, 8)]
        self.targets = [match(2001, 1)]
        self.membership = {(s, 'ENG:' + c): 'E2' for s in (2000, 2001) for c in 'AB'}

    def network(self, version):
        return Domestic(self.train, self.targets, self.membership, 2001, fresh.TIERS, version)

    def test_baseline_matches_registered_likelihood(self):
        net = self.network('base')
        x = np.linspace(-.5, .5, 5)
        z, precision, evidence = conditional(net, x)
        full = conditional_fit(net.with_rows(np.arange(8) < 7), 1 - net.y, x)
        np.testing.assert_allclose(z, full.mode, atol=1e-8)
        np.testing.assert_allclose(precision.toarray(), full.factor @ full.factor.T, atol=1e-8)
        self.assertAlmostEqual(evidence, full.log_evidence)

    def test_each_margin_against_direct_cdf(self):
        net = self.network('clue')
        x = np.zeros(len(net.location))
        u, v, w, left, right, *_ = likelihood(net, x)
        state = net.prior(x)[1]
        state[net.index['club', 2000, 'ENG:A']] = .75
        state[net.index['style', 2000, 'ENG:B']] = -.07
        observed = expit(u @ state + left)
        observed[1:-1] *= expit(v @ state + right) * (1 - np.exp(-(w @ state)))
        for i, (_, _, shot) in enumerate(self.train):
            scale = 1 if shot is not None else 1 / np.sqrt(1 + 768 / (225 * np.pi**2) * (.4 * .7)**2)
            gap = 1.1 + (.4 * (shot - .5 * 1.1 - .07) if shot is not None else 0.)
            cdf = expit(scale * (np.array([-np.inf, -2.75, -1.65, -.55, .55, 1.65, 2.75, np.inf]) - gap))
            self.assertAlmostEqual(observed[i], np.diff(cdf)[i])

    def test_future_training_row_and_repeated_target_rejected(self):
        with self.assertRaisesRegex(ValueError, 'training'):
            forecast([(self.targets[0], 1, .5)], self.targets, fresh.TIERS, 2001, 'clue')
        with self.assertRaisesRegex(ValueError, 'repeated'):
            forecast(self.train, self.targets * 2, fresh.TIERS, 2001, 'N')

    def test_elo_uses_earlier_seasons_and_return_carries_january_change(self):
        net = self.network('clue')
        self.assertEqual(set(net.elo), {(2001, 'ENG:A'), (2001, 'ENG:B')})
        self.assertAlmostEqual(sum(net.elo.values()), 0.)
        net = Domestic(self.train, [match(2002, 1)], {(s, 'ENG:' + c): 'E2' for s in (2000, 2002) for c in 'AB'},
                       2002, fresh.TIERS, 'clue')
        a, _, _ = net.prior(np.zeros(len(net.location)))
        row = a.toarray()[net.index['club', 2002, 'ENG:A']]
        for k in ('club', 'drift'):
            self.assertAlmostEqual(row[net.index[k, 2000, 'ENG:A']], -.8**2)
        self.assertAlmostEqual(row[net.index['entrant',]], -.36)

    def test_only_two_files_reach_a_fit_and_tampering_stops_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            data = {'2004-fixtures.json': [['2004-08-01', 'E2', 'ENG:A', 'ENG:B']],
                    '2004-train.json': [[s, [f'{s}-08-01', 'E2', 'ENG:A', 'ENG:B'], 1, None] for s in range(2000, 2004)]}
            for file, rows in data.items():
                fresh.write(folder / file, rows)
            hashes = {file: digest(folder / file) for file in data}
            with patch.object(fresh.subprocess, 'run') as run:
                run.return_value.stdout = json.dumps(dict(identity=fresh.identity()))
                fresh.isolated_fit(folder, hashes, 2004, 'base')
                self.assertNotIn(str(fresh.LOCAL), run.call_args.args[0])
                self.assertNotIn('scores', run.call_args.kwargs['input'])
                run.return_value.stdout = '{"identity": {}}'
                with self.assertRaisesRegex(ValueError, 'different code'):
                    fresh.isolated_fit(folder, hashes, 2004, 'base')
            (folder / '2004-train.json').write_text('[]')
            with self.assertRaisesRegex(ValueError, 'Changed file'):
                fresh.isolated_fit(folder, hashes, 2004, 'base')
            with self.assertRaises(FileExistsError):
                fresh.write(folder / '2004-train.json', {})


class WeeklyTests(unittest.TestCase):
    def setUp(self):
        self.train = [(match(y, n, *'ABCAB'[n % 3:n % 3 + 2]), n % 4 - 1, .1 * n - .5)
                      for y in range(1997, 2001) for n in range(1, 13)]
        self.season = [(match(2001, n, *'ABCAB'[n % 3:n % 3 + 2]), 3, 1.5) for n in range(1, 28)]
        self.targets = [f for f, _, _ in self.season]
        self.july, _, self.settings, _ = forecast(self.train, self.targets, fresh.TIERS, 2001, 'clue')

    def run_weekly(self, season, days=7):
        return weekly(self.train, season, self.targets, fresh.TIERS, 2001, 'clue', self.settings, days)

    def test_later_results_never_change_an_earlier_forecast(self):
        before = self.run_weekly(self.season)
        # Updates fall every seven days from 1 July, so 5, 12, 19 and 26 August.
        for update in (5, 12, 19, 26):
            changed = [(f, -3, -1.5) if f.day.day >= update else (f, g, s) for f, g, s in self.season]
            after = self.run_weekly(changed)
            early = np.array([f.day.day < update + 7 for f in self.targets])
            np.testing.assert_array_equal(before[early], after[early])
            if not early.all():
                self.assertGreater(abs(before - after)[~early].max(), .01)

    def test_a_single_update_is_the_july_forecast(self):
        np.testing.assert_allclose(self.run_weekly(self.season, 365), self.july, atol=.02)

    def test_results_from_the_season_cannot_enter_the_july_history(self):
        with self.assertRaisesRegex(ValueError, 'wrong season'):
            weekly(self.train + self.season[:1], [], self.targets, fresh.TIERS, 2001, 'clue', self.settings)


class RunnerTests(unittest.TestCase):
    ORIGINS = range(2004, 2006)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.hashes, self.failures, self.fits = {}, {}, 0
        for year in self.ORIGINS:
            keys = [[f'{year}-08-{d:02d}', div, *(f'{fresh.COUNTRY[div[0]]}:{c}' for c in pair)]
                    for d, pair in enumerate(('AB', 'BC', 'CA'), 1) for div in ('E2', 'D2')]
            for kind, rows in (('fixtures', keys), ('scores', [[k, i % 3] for i, k in enumerate(keys)])):
                path = self.folder / f'{year}-{kind}.json'
                fresh.write(path, rows)
                self.hashes[path.name] = digest(path)
        patcher = patch.multiple(fresh, COVERAGE={self.ORIGINS: (12, 2, 4)}, isolated_fit=self.fit)
        patcher.start()
        self.addCleanup(patcher.stop)

    def fit(self, folder, hashes, year, name):
        self.fits += 1
        keys = json.loads((folder / f'{year}-fixtures.json').read_text())
        if name in self.failures:
            return dict(keys=keys, failed=self.failures[name])
        clubs = {c: t for div in ('ENG', 'GER') for c, t in zip((f'{div}:{x}' for x in 'ABC'), ('top', 'middle', 'bottom'))}
        return dict(keys=keys, third=clubs, p=[[.4, .3, .3]] * len(keys))

    def lock(self):
        return fresh.lock(self.folder, self.hashes, 'token', self.ORIGINS)

    def test_interrupted_lock_resumes_and_gives_the_same_digest(self):
        first = self.lock()
        self.assertEqual(self.fits, 10)
        (self.folder / 'locked.json').unlink()
        (self.folder / '2005-clue.lock').unlink()
        self.assertEqual(self.lock(), first)
        self.assertEqual(self.fits, 11)

    def test_changed_or_missing_forecast_stops_scoring(self):
        locked = self.lock()
        path = self.folder / '2004-N.json'
        saved = path.read_text()
        path.write_text(saved.replace('0.4', '0.5'))
        with self.assertRaisesRegex(ValueError, 'Changed file'):
            fresh.score(self.folder, self.hashes, locked, self.ORIGINS)
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            fresh.score(self.folder, self.hashes, locked, self.ORIGINS)
        self.assertFalse((self.folder / 'scoring.json').exists())

    def test_scoring_happens_once_but_can_recover_from_a_crash(self):
        locked = self.lock()
        with patch.object(fresh, 'evaluate', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            fresh.score(self.folder, self.hashes, locked, self.ORIGINS)
        self.assertIsNone(fresh.score(self.folder, self.hashes, locked, self.ORIGINS)['candidate'])
        with self.assertRaisesRegex(ValueError, 'Already scored'):
            fresh.score(self.folder, self.hashes, locked, self.ORIGINS)
        with self.assertRaisesRegex(ValueError, 'already started'):
            self.lock()

    def test_wrong_count_stops_before_any_score_is_read(self):
        locked = self.lock()
        for year in self.ORIGINS:
            (self.folder / f'{year}-scores.json').unlink()
        with patch.object(fresh, 'COVERAGE', {self.ORIGINS: (13, 2, 4)}), self.assertRaisesRegex(ValueError, 'coverage'):
            fresh.score(self.folder, self.hashes, locked, self.ORIGINS)
        self.assertFalse((self.folder / 'scoring.json').exists())

    def test_interrupted_prepare_resumes_and_wrong_count_writes_nothing(self):
        origins, tmp = range(2004, 2005), tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source, folder = Path(tmp.name) / 'E2.csv', Path(tmp.name) / 'out'
        source.write_text('Date,HomeTeam,AwayTeam,FTHG,FTAG\n01/09/2004,A,B,2,1\n')
        frozen = dict(raw={source.name: digest(source)})
        with patch.multiple(fresh, raw_files=lambda last: [(2004, 'E2', source)], COVERAGE={origins: (2, 1, 1)}):
            with self.assertRaisesRegex(ValueError, 'coverage'):
                fresh.prepare(folder, origins, frozen)
            self.assertEqual(list(folder.iterdir()), [])
            fresh.COVERAGE[origins] = 1, 1, 1
            fresh.write(folder / '2004-train.json', [])  # as an interrupted run leaves it
            token = fresh.prepare(folder, origins, frozen)
            files = fresh.read(folder / 'prepared.json', token)['files']
            self.assertEqual(files, {f: digest(folder / f) for f in files})
            with self.assertRaisesRegex(ValueError, 'Already prepared'):
                fresh.prepare(folder, origins, frozen)

    def test_a_file_is_written_whole_and_never_replaced(self):
        path = self.folder / 'new.json'
        with self.assertRaises(ValueError):
            fresh.write(path, float('nan'))
        self.assertFalse(path.exists())
        fresh.write(path, 1)
        with self.assertRaises(FileExistsError):
            fresh.write(path, 2)
        self.assertEqual(path.read_text(), '1')
        self.assertEqual(list(self.folder.glob('tmp*')), [])

    def test_a_crash_after_linking_cannot_expose_the_file_to_a_retry(self):
        path = self.folder / 'new.json'
        fresh.write(path, 1)
        for name in ('new.part', 'tmpleft'):  # a second name for the same data, as a crash would leave it
            os.link(path, self.folder / name)
        with self.assertRaises(FileExistsError):
            fresh.write(path, 2)
        self.assertEqual(path.read_text(), '1')

    def test_failed_fit_drops_that_version_only(self):
        self.failures['clue'] = 'no convergence'
        result = fresh.score(self.folder, self.hashes, self.lock(), self.ORIGINS)
        self.assertEqual(set(result['versions']), {'C', 'curve', 'N'})
        self.assertEqual(result['failed'], {'clue': 'no convergence'})

    def test_failed_reference_means_no_candidate(self):
        self.failures['curve'] = 'no convergence'
        result = fresh.score(self.folder, self.hashes, self.lock(), self.ORIGINS)
        self.assertEqual(result, dict(failed=self.failures, candidate=None))

    def test_unpublished_digest_is_refused(self):
        with patch.object(fresh.subprocess, 'run') as run:
            run.return_value.stdout = 'digest abc'
            fresh.published('abc')
            for token in ('abd', None):
                with self.assertRaisesRegex(ValueError, 'Publish'):
                    fresh.published(token)


class DecisionTests(unittest.TestCase):
    def test_every_change_matches_direct_recalculation(self):
        rng = np.random.default_rng(20261227)
        n = 52
        y = rng.integers(3, size=n)
        p = rng.dirichlet(np.ones(3), size=n)
        delta = np.log(p / rng.dirichlet(np.ones(3), size=n))
        thirds = rng.choice(['top', 'middle', 'bottom'], size=(n, 2))
        seasons = np.arange(n) % 4
        countries = np.arange(n) % 3
        groups = [seasons, seasons * 3 + countries, np.arange(n) % 7]
        cases = scenarios(y)
        passed, equal, summary = gains(delta, y, seasons, countries, cases, groups)
        observed_gaps = gaps(p, y, thirds, cases)
        margins = []
        for j, (idx, result, remove) in enumerate(zip(*cases, strict=True)):
            keep = np.ones(n, bool)
            keep[idx] = not remove
            outcome = y.copy()
            outcome[idx] = result
            d = delta[np.arange(n), outcome][keep]
            errors = []
            for labels in groups:
                residuals = np.bincount(labels[keep], weights=d - d.mean())
                errors.append(residuals.std(ddof=1) * np.sqrt(len(residuals)) / len(d))
            margins.append(d.mean() - 2 * max(errors))
            self.assertEqual(passed[j], d.mean() >= .0005 and margins[-1] > 0)
            self.assertAlmostEqual(equal[j], np.mean([d[countries[keep] == c].mean() for c in set(countries)]))
            residual = (1 - outcome / 2 - p[:, 0] - .5 * p[:, 1])[keep]
            for k, t in enumerate(['top', 'middle']):
                endpoints = np.column_stack([residual, -residual])[thirds[keep] == t]
                self.assertAlmostEqual(observed_gaps[k, j], 100 * endpoints.mean())
        self.assertAlmostEqual(min(margins), summary['worst_margin'])

    def test_one_result_can_veto_a_nominal_pass(self):
        n = 120
        y = np.zeros(n, dtype=int)
        ix = np.arange(n)
        thirds = np.tile([['top', 'middle']], (n, 1))
        base = np.tile([.4, .2, .4], (n, 1))
        clue = np.tile([.405, .2, .395], (n, 1))
        clue[0] = [.405, .594999, .000001]
        report = evaluate({'base': base, 'curve': base, 'clue': clue}, y, thirds, ix % 4, ix % 3, ix % 3)
        self.assertTrue(report['versions']['clue']['nominal_pass'])
        self.assertEqual(report['versions']['clue']['failures_after_substitution'], 1)
        self.assertIsNone(report['candidate'])


if __name__ == '__main__':
    unittest.main()
