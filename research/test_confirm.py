from datetime import date, timedelta
from itertools import permutations
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import numpy as np

from research import confirm
from research.fresh import TIERS
from research.weekly import weekly


SETTINGS = dict(clue=[-.5, 1.8, -.7, -.9, -.8, 0., 0., -.7, -.35, .4, -1.9, -2.3], base=[-.5, 1.8, -.7, -.9, -.8])


def season(year, clubs, rng, div='E2'):
    rows = []
    for i, (home, away) in enumerate(permutations(clubs, 2)):
        day = date(year, 8, 5) + timedelta(int(rng.integers(0, 250)))
        rows.append([[day.isoformat(), div, f'ENG:{home}', f'ENG:{away}'], int(rng.integers(-3, 4)), None if i % 5 == 0 else float(rng.normal())])
    return sorted(rows, key=lambda r: r[0])


def direct(**task):
    """Skip the slow settings fit and the sandbox."""
    if task['kind'] == 'settings':
        return dict(settings=SETTINGS[task['version']])
    return confirm.work(**task)


class DownloadTests(unittest.TestCase):
    def test_only_the_named_division_is_kept_and_only_after_publishing(self):
        def reply(request, timeout):
            div = request.full_url.split('/')[-1][:-4]
            body = b'Div,Date,HomeTeam,AwayTeam,FTHG,FTAG\r\n%s,1\r\n,\r\n,,,,,,2.5\r\n' % (b'E0' if div == 'G1' else div.encode())
            return mock.MagicMock(__enter__=lambda s: mock.Mock(read=lambda: body))

        with tempfile.TemporaryDirectory() as folder, mock.patch.object(confirm, 'NEW', Path(folder)), \
                mock.patch.object(confirm, 'urlopen', side_effect=reply) as web, mock.patch.object(confirm.time, 'sleep'):
            with mock.patch.object(confirm, 'published', side_effect=ValueError), self.assertRaises(ValueError):
                confirm.download()
            web.assert_not_called()
            with mock.patch.object(confirm, 'published'), self.assertRaisesRegex(ValueError, 'G1-1213.csv is empty or holds another division'):
                confirm.download()
            self.assertEqual({p.name for p in Path(folder).iterdir()}, {f.name for y, d, f in confirm.raw_files(confirm.SCORED) if y >= 2012 and d != 'G1'})


class ForecastTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(4)
        self.seasons = {y: season(y, 'ABCDEF' if y % 2 else 'ABCDEG', rng) for y in range(2008, 2013)}

    def weeks(self, seasons):
        start = date(2012, 7, 1)
        return sorted({(date.fromisoformat(r[0][0]) - start).days // 7 for r in seasons[2012]})

    def forecasts(self, seasons, version='clue'):
        return [direct(kind='update', settings=SETTINGS[version], **confirm.job(seasons, 2012, version, w))['p'] for w in self.weeks(seasons)]

    def test_each_update_matches_the_published_weekly_code(self):
        rows = lambda y: [(confirm.fixture(y, k), g, s) for k, g, s in self.seasons[y]]
        train = [r for y in range(2008, 2012) for r in rows(y)]
        for version in ('clue', 'base'):
            whole = weekly(train, rows(2012), [f for f, _, _ in rows(2012)], TIERS, 2012, version, SETTINGS[version])
            np.testing.assert_allclose(np.concatenate(self.forecasts(self.seasons, version)), whole, atol=1e-9)

    def test_later_results_never_reach_an_earlier_forecast(self):
        before, weeks = self.forecasts(self.seasons), self.weeks(self.seasons)
        middle = len(weeks) // 2
        cut = (date(2012, 7, 1) + timedelta(7 * weeks[middle])).isoformat()
        changed = {**self.seasons, 2012: [[k, 3 if g < 0 else -3, 2.] if k[0] >= cut else [k, g, s] for k, g, s in self.seasons[2012]]}
        after = self.forecasts(changed)
        self.assertEqual(before[:middle + 1], after[:middle + 1])
        self.assertNotEqual(before[middle + 1:], after[middle + 1:])

    def test_a_job_holds_no_result_from_its_week_or_later(self):
        for week in self.weeks(self.seasons):
            task = confirm.job(self.seasons, 2012, 'clue', week)
            day = (date(2012, 7, 1) + timedelta(7 * week)).isoformat()
            self.assertTrue(all(r[0][0] < day for r in task['seen']))
            self.assertTrue(all(len(k) == 4 and k[0] >= day for k in task['fixtures']))
        july = confirm.job(self.seasons, 2012, 'clue')
        self.assertEqual((july['seen'], len(july['fixtures'])), ([], 30))

    def test_lock_resumes_and_reports_a_failure_without_reading_scores(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(confirm, 'raw_files', return_value=[]), \
                mock.patch.object(confirm, 'load', return_value=(self.seasons, {})):
            folder = Path(folder)
            token = confirm.prepare(folder, (2012,), dict(raw={}, counts={}))
            calls = []
            def broken(**task):
                calls.append(task['kind'])
                if len(calls) == 9:
                    raise KeyboardInterrupt
                return direct(**task)
            with self.assertRaises(KeyboardInterrupt):
                confirm.lock(folder, token, (2012,), broken)
            locked = confirm.lock(folder, token, (2012,), direct)
            self.assertEqual(confirm.lock(folder, token, (2012,), broken), locked)
            p, rows = confirm.collect(folder, locked, (2012,))
            self.assertEqual((len(rows), confirm.sealed_forecasts(folder, locked)[2], {len(q) for q in p.values()}), (30, {}, {30}))
            with self.assertRaisesRegex(ValueError, 'Already prepared'):
                confirm.prepare(folder, (2012,), dict(raw={}, counts={}))
            path = next((folder / 'forecasts').glob('2012-clue-0*.json'))
            path.write_text(path.read_text().replace('"p": [[0.', '"p": [[0.1', 1))
            with self.assertRaisesRegex(ValueError, 'changed or belongs'):
                confirm.lock(folder, token, (2012,), direct)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(confirm, 'raw_files', return_value=[]), \
                mock.patch.object(confirm, 'load', return_value=(self.seasons, {})):
            folder = Path(folder)
            token = confirm.prepare(folder, (2012,), dict(raw={}, counts={}))
            locked = confirm.lock(folder, token, (2012,), lambda **t: dict(failed='x') if t['version'] == 'base' else direct(**t))
            result = confirm.score(folder, locked, (2012,))
            self.assertIsNone(result['passed'])
            self.assertFalse((folder / 'scoring.json').exists())


class ParserTests(unittest.TestCase):
    def rows(self, text, year=2013, div='E2'):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'x.csv'
            path.write_text('Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,HS,AS\n' + text)
            return confirm.parse(path, year, div)

    def test_incomplete_rows_are_counted_and_blank_ones_ignored(self):
        rows, dropped = self.rows('E2,10/08/13,,A,B,5,0,9,4\nE2,11/08/2013,,A,C,,,,\nE2,12/08/2013,,,C,1,1,,\n,,,,,,,,\nE2,13/08/2013,,B,A,1,1,0,0\n')
        self.assertEqual([r[:2] for r in rows], [(['2013-08-10', 'E2', 'ENG:A', 'ENG:B'], 3), (['2013-08-13', 'E2', 'ENG:B', 'ENG:A'], 0)])
        self.assertAlmostEqual(rows[0][2], np.log(9.5 / 4.5))
        self.assertIsNone(rows[1][2])
        self.assertEqual(dropped, dict(incomplete=2, late_club=0))

    def test_a_bad_file_stops_the_run_without_showing_its_values(self):
        with self.assertRaisesRegex(ValueError, 'x.csv, row 2') as error:
            self.rows('E2,10/08/13,,A,B,2-1,0,9,4\n')
        self.assertNotIn('2-1', str(error.exception))
        with self.assertRaisesRegex(ValueError, 'no FTAG column'):
            confirm.records(b'Div,Date,HomeTeam,AwayTeam,FTHG,AwayScore\nG1,1,A,B,1,0\n', 'G1', 'x.csv')
        with self.assertRaisesRegex(ValueError, 'another division'):
            confirm.records(b'Div,Date,HomeTeam,AwayTeam,FTHG,FTAG\nE0,1,A,B,1,0\n', 'E2', 'x.csv')

    def test_seasons_of_one_country_cannot_overlap(self):
        files = [(2019, 'I2', Path('I2-1920.csv')), (2020, 'I2', Path('I2-2021.csv'))]
        def parse(path, year, div, aliases):
            day = '2020-08-20' if year == 2019 else '2020-08-15'
            return [([day, div, 'ITA:A', 'ITA:B'], 1, None)], dict(incomplete=0, late_club=0)
        with mock.patch.object(confirm, 'raw_files', return_value=files), mock.patch.object(confirm, 'parse', side_effect=parse), \
                self.assertRaisesRegex(ValueError, 'starts before'):
            confirm.load((2020,))

    def test_only_2019_may_finish_after_june(self):
        self.assertEqual(len(self.rows('E2,15/07/2020,,A,B,1,0,,\nE2,15/09/2019,,B,A,1,0,,\n', 2019)[0]), 2)
        with self.assertRaisesRegex(ValueError, 'Invalid match'):
            self.rows('E2,15/07/2014,,A,B,1,0,,\n')

    def test_a_club_that_first_appears_after_december_is_left_out(self):
        rows, dropped = self.rows('E2,10/08/2013,,A,B,1,0,,\nE2,10/05/2014,,A,Z,1,0,,\nE2,11/05/2014,,B,A,1,0,,\n')
        self.assertEqual((len(rows), dropped['late_club']), (2, 1))


class JudgeTests(unittest.TestCase):
    def sample(self, n=1200):
        rng = np.random.default_rng(7)
        strength = rng.normal(0, .9, n)
        def chances(x):
            home, away = 1 / (1 + np.exp(.6 - x)), 1 / (1 + np.exp(.6 + x))
            return np.column_stack([home, 1 - home - away, away])
        truth = chances(strength)
        y = (rng.random(n)[:, None] > truth.cumsum(1)).sum(1)
        weak = chances(np.zeros(n))
        return dict(clue=truth, base=weak, july=weak, elo=weak, elo_18=weak), y, np.arange(n) % 11, np.array(['ENG', 'SCO', 'GER'])[np.arange(n) % 3]

    def test_every_altered_sample_matches_direct_recalculation(self):
        p, y, _, countries = self.sample(40)
        countries[:3] = 'ENG', 'SCO', 'GER'
        delta = np.log(p['clue']) - np.log(p['base'])
        def direct(keep, y):
            v = delta[np.arange(len(y)), y]
            return v[keep].mean(), np.mean([v[keep & (countries == c)].mean() for c in np.unique(countries)])
        every, cases = np.ones(40, bool), []
        cases.append(direct(every, y))
        cases += [direct(np.arange(40) != i, y) for i in range(40)]
        for step in (1, 2):
            for i in range(40):
                z = y.copy(); z[i] = (z[i] + step) % 3
                cases.append(direct(every, z))
        np.testing.assert_allclose(np.column_stack(confirm.mean_gains(delta, y, countries)), cases)

    def test_a_better_model_beats_its_opponents_and_an_equal_one_does_not(self):
        p, *rest = self.sample(24000)
        self.assertTrue(confirm.judge(p, *rest)['passed'])
        same = confirm.judge({**p, 'elo': p['clue']}, *rest)
        self.assertFalse(same['passed'])
        self.assertFalse(same['checks']['elo']['gain'])
        self.assertTrue(all(same['checks']['base'].values()))

    def test_the_reported_elo_decides_nothing(self):
        p, *rest = self.sample(24000)
        self.assertTrue(confirm.judge({**p, 'elo_18': p['clue']}, *rest)['passed'])

    def test_biased_forecasts_fail_calibration(self):
        p, *rest = self.sample(24000)
        q = p['clue'] * [1.15, 1, .85]
        result = confirm.judge({**p, 'clue': q / q.sum(1, keepdims=True)}, *rest)
        self.assertFalse(all(result['checks']['calibration'].values()))


if __name__ == '__main__':
    unittest.main()
