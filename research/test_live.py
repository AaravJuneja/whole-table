from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import json
import tempfile
import unittest
from unittest import mock

import numpy as np

from research import live
from research.elo import elo
from research.test_confirm import SETTINGS, season
from research.weekly import weekly


ELO = json.loads((live.ROOT / 'research' / 'elo.json').read_text())['elo']
HEAD = 'Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,HS,AS\n'


def game(day, home='ENG:A', away='ENG:B', clock='T15:00Z', div='E2'):
    return dict(division=div, home=home, away=away, date=day, kickoff=day + clock)


class ReadingTests(unittest.TestCase):
    def test_uk_time_countries_and_unfinished_matches(self):
        rows = live.results((HEAD + 'SP1,15/08/2026,20:00,X,Y,5,1,9,4\nSP1,20/12/2026,20:00,Y,X,,,,\n').encode(), 'SP1', 2026)
        self.assertEqual([(r[0], r[1], r[3]) for r in rows], [(['2026-08-15', 'SP1', 'ESP:X', 'ESP:Y'], 3, '2026-08-15T19:00Z')])
        self.assertEqual(live.kickoff(date(2026, 12, 20), '20:00').hour, 20)
        with self.assertRaisesRegex(ValueError, 'Unexpected columns'):
            live.results(b'Div,Date,HT,AT,HG,AG\nE0,15/08/2026,X,Y,1,0\n', 'E0', 2026)
        self.assertEqual(live.club('B1', 'Waasland-Beveren'), live.club('B1', 'Beveren'))
        self.assertEqual({live.country(d) for d in ('E0', 'EC')} | {live.country('SC0')}, {'ENG', 'SCO'})

    def test_fixtures_keep_no_odds_and_no_other_division(self):
        listed = live.fixtures(b'\xef\xbb\xbfDiv,Date,Time,HomeTeam,AwayTeam,B365H\nE0,02/01/2027,15:00,A,B,1.5\nXX,02/01/2027,15:00,C,D,2\n')
        self.assertEqual(listed, [game('2027-01-02', div='E0')])


class SelectionTests(unittest.TestCase):
    now = datetime(2027, 1, 2, 14, 0, tzinfo=timezone.utc)

    def test_first_forecast_stands_unless_the_match_moves_over_a_week(self):
        batches = [dict(matches=[game('2027-01-02')])]
        self.assertEqual(live.wanted([game('2027-01-09')], batches, self.now), [])
        self.assertEqual(len(live.wanted([game('2027-01-10')], batches, self.now)), 1)
        self.assertEqual(len(live.wanted([game('2027-01-02', home='ENG:C')], batches, self.now)), 1)

    def test_late_matches_are_left_out(self):
        self.assertEqual(len(live.wanted([game('2027-01-02', clock='T14:20Z')], [], self.now)), 1)
        self.assertEqual(live.wanted([game('2027-01-02', clock='T14:19Z')], [], self.now), [])


class PredictionTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(4)
        self.history = {y: [[*r, ''] for r in season(y, 'ABCDEF' if y % 2 else 'ABCDEG', rng)] for y in range(2020, 2026)}
        self.current = [[*r, ''] for r in season(2026, 'ABCDEF', rng)]
        self.targets = [game(r[0][0], r[0][2], r[0][3]) for r in self.current if '2026-10-20' <= r[0][0] < '2026-12-31']
        self.rosters = live.rosters_of(self.current)

    def predict(self, current):
        return live.predict(self.history, 2026, current, self.targets, self.rosters, SETTINGS, ELO)

    def test_forecasts_match_the_tested_code(self):
        p = self.predict(self.current)
        train = [r for y in range(2022, 2026) for r in live.rows_of(y, self.history[y])]
        wanted = [live.fixture(2026, live.key(m)) for m in self.targets]
        for v in ('clue', 'base'):
            np.testing.assert_allclose(p[v], weekly(train, live.rows_of(2026, self.current), wanted, live.TIERS, 2026, v, SETTINGS[v]), atol=1e-7)
        rows = [r for y in range(2020, 2026) for r in live.rows_of(y, self.history[y])] + live.rows_of(2026, self.current)
        full = {f.key: x for (f, _, _), x in zip(rows, elo(rows, live.TIERS, ELO), strict=True)}
        np.testing.assert_allclose(p['elo'], [full[f.key] for f in wanted], atol=1e-7)

    def test_a_result_from_the_day_itself_or_later_changes_nothing(self):
        last = max(m['date'] for m in self.targets)
        changed = [[r[0], -r[1], 9., ''] if r[0][0] >= last else r for r in self.current]
        p, q = self.predict(self.current), self.predict(changed)
        self.assertEqual(p, q)

    def test_a_new_season_starts_from_full_club_lists(self):
        self.targets = [game('2026-08-01', 'ENG:A', 'ENG:New')]
        self.rosters['E2'].append('ENG:New')
        p = self.predict([])
        self.assertTrue(all(np.isclose(sum(p[n][0]), 1) for n in live.NAMES))
        self.rosters = {'E2': ['ENG:A', 'ENG:New']}
        self.assertNotEqual(p['elo'], self.predict([])['elo'])
        self.rosters = {'E2': ['ENG:A']}
        with self.assertRaisesRegex(ValueError, 'Unknown club'):
            self.predict([])


class RecordTests(unittest.TestCase):
    def test_a_changed_batch_breaks_the_chain(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'batches'
            path.mkdir()
            (path / '0001.json').write_text(live.text(dict(number=1, previous=None, matches=[])))
            first = live.digest(path / '0001.json')
            (path / '0002.json').write_text(live.text(dict(number=2, previous=first, matches=[])))
            self.assertEqual(len(live.load_batches(Path(folder))[0]), 2)
            (path / '0001.json').write_text(live.text(dict(number=1, previous=None, matches=[1])))
            with self.assertRaisesRegex(ValueError, 'Broken chain at 0002'):
                live.load_batches(Path(folder))

    def test_only_a_forecast_signed_before_both_kickoffs_counts(self):
        forecast = game('2027-01-02') | {n: [.4, .3, .3] for n in live.NAMES}
        signed = datetime(2027, 1, 2, 14, 50, tzinfo=timezone.utc)
        def first(moment, day='2027-01-02', began='2027-01-02T15:00Z'):
            played = [[[day, 'E2', 'ENG:A', 'ENG:B'], 1, None, began]]
            return live.ledger([dict(matches=[forecast])], [moment], played, '2027-01-01T00:00Z')[0]['forecast']
        self.assertEqual(first(signed), forecast)
        self.assertIsNone(first(signed + timedelta(seconds=1)))
        self.assertIsNone(first(None))
        self.assertIsNone(first(signed, began='2027-01-02T14:30Z'))
        self.assertEqual(first(signed, '2027-01-09', '2027-01-09T15:00Z'), forecast)
        self.assertIsNone(first(signed, '2027-01-10', '2027-01-10T15:00Z'))
        self.assertIsNone(first(signed + timedelta(hours=2), '2027-01-09', '2027-01-09T15:00Z'))


    def test_a_result_without_a_kickoff_time_is_a_miss(self):
        table = b'Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,HS,AS\nE2,02/01/2027,,A,B,1,0,5,3\nE2,02/01/2027,15:00,C,D,1,0,5,3\n'
        forecasts = [game('2027-01-02') | {n: [.4, .3, .3] for n in live.NAMES} | dict(home=f'ENG:{a}', away=f'ENG:{b}') for a, b in ('AB', 'CD')]
        rows = live.ledger([dict(matches=forecasts)], [datetime(2027, 1, 1, tzinfo=timezone.utc)], live.results(table, 'E2', 2026))
        self.assertEqual([(r['home'], r['forecast'] is not None) for r in rows], [('ENG:A', False), ('ENG:C', True)])

    def test_one_forecast_counts_for_one_result(self):
        forecast = game('2027-01-05') | {n: [.4, .3, .3] for n in live.NAMES}
        played = [[[day, 'E2', 'ENG:A', 'ENG:B'], 1, None, f'{day}T15:00Z'] for day in ('2027-01-06', '2027-01-11')]
        rows = live.ledger([dict(matches=[forecast])], [datetime(2027, 1, 1, tzinfo=timezone.utc)], played)
        self.assertEqual([r['forecast'] is not None for r in rows], [True, False])

    def test_without_its_worktree_nothing_touches_the_main_folder(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(live, 'BRANCH', Path(folder)), \
                mock.patch.object(live.subprocess, 'run') as run, self.assertRaisesRegex(ValueError, 'not a worktree'):
            live.git('reset', '--hard')
        run.assert_not_called()

    def test_the_matches_that_decide_are_the_first_settled_ones(self):
        day = lambda i: (date(2027, 1, 1) + timedelta(i // 4)).isoformat()
        played = [[[day(i), 'E2', f'ENG:{i % 4}', 'ENG:Z'], 0, None, day(i) + 'T15:00Z'] for i in range(40)]
        early = [['2026-12-31', 'E2', 'ENG:0', 'ENG:Z'], 0, None, '2026-12-31T23:59Z']
        with mock.patch.object(live, 'SIZE', 38):
            rows = live.cohort([early, *reversed(played)], datetime(2027, 3, 1, tzinfo=timezone.utc))
            self.assertEqual(rows, played[:38])
            with self.assertRaisesRegex(ValueError, 'Too early'):
                live.cohort(played, datetime(2027, 2, 8, tzinfo=timezone.utc))

    def test_a_match_without_a_time_keeps_its_place_and_waits_for_the_end_of_its_day(self):
        played = [[['2027-01-01', 'E2', f'ENG:{a}', 'ENG:X'], 0, None, '2027-01-01T00:00Z' + mark] for a, mark in (('Z', ''), ('A', live.UNTIMED))]
        with mock.patch.object(live, 'SIZE', 1):
            self.assertEqual(live.cohort(played, datetime(2027, 3, 1, tzinfo=timezone.utc)), played[1:])
            with self.assertRaisesRegex(ValueError, 'Too early'):
                live.cohort(played, datetime(2027, 1, 31, 12, tzinfo=timezone.utc))
        self.assertEqual(live.end_of(date(2027, 10, 31)) - live.kickoff(date(2027, 10, 31), None), timedelta(hours=25))

    def test_a_signature_without_a_log_time_proves_nothing(self):
        answer = json.dumps([dict(verificationResult=dict(verifiedTimestamps=[dict(type='TimestampAuthority', timestamp='2027-01-01T00:00:00Z')]))])
        with mock.patch.object(live.subprocess, 'run', return_value=mock.Mock(stdout=answer)):
            self.assertIsNone(live.signed_at(Path('batch')))


class JudgeTests(unittest.TestCase):
    def rows(self, clue, other, missed=0):
        rng, rows = np.random.default_rng(1), []
        for i in range(live.SIZE):
            true = rng.dirichlet([4, 3, 3])
            day = date(2027, 1, 1) + timedelta(i // 23)
            f = dict(clue=(clue * true + (1 - clue) / 3).tolist(), base=(other * true + (1 - other) / 3).tolist())
            rows.append(dict(kickoff=f'{day}T15:00Z', outcome=int(rng.choice(3, p=true)), forecast=None if i < missed else f | dict(elo=f['base'])))
        return rows

    def test_a_better_forecast_passes_and_an_equal_one_does_not(self):
        self.assertTrue(live.judge(self.rows(1, .6))['passed'])
        same = live.judge(self.rows(1, 1))
        self.assertFalse(same['passed'] or same['against']['elo']['passed'])

    def test_misses_shrink_the_lead_and_too_many_fail(self):
        full, some, many = (live.judge(self.rows(1, .6, n)) for n in (0, 700, 900))
        self.assertLess(some['against']['elo']['lead'], full['against']['elo']['lead'])
        self.assertTrue(some['passed'])
        self.assertTrue(many['against']['elo']['passed'] and not many['passed'])

    def test_no_forecasts_at_all_is_a_failure(self):
        report = live.judge(self.rows(1, .6, live.SIZE))
        self.assertFalse(report['passed'])
        self.assertIsNone(json.loads(live.text(report))['calibration']['draws']['low'])

    def test_a_clear_bias_fails(self):
        rows = self.rows(1, .6)
        for r in rows:
            r['outcome'] = 1 if r['outcome'] == 2 and r['forecast']['clue'][2] > .4 else r['outcome']
        self.assertTrue(live.judge(rows)['calibration']['draws']['failed'])

    def test_the_interval_allows_for_neighbouring_weeks(self):
        weeks = np.repeat(np.arange(60), 50)
        slow = np.repeat(np.repeat([1., -1.], 6).tolist() * 5, 50)
        fast = np.repeat([1., -1.] * 30, 50)
        self.assertGreater(live.interval(slow, weeks, .95)[1], 1.5 * live.interval(fast, weeks, .95)[1])


if __name__ == '__main__':
    unittest.main()
