from collections import defaultdict
from datetime import date, timedelta
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

import numpy as np

from research import scoring, sealed


DIVISIONS = {'E0': 'ENG', 'E1': 'ENG', 'SP1': 'ESP', 'austria': 'austria'}


def invented(years, seed=1):
    """Four small leagues and UEFA matches between them, in the stored form."""
    rng, seasons = np.random.default_rng(seed), {}
    for year in years:
        rows = []
        for div, land in DIVISIONS.items():
            clubs = [f'{land}:{div}{i}' for i in range(6)]
            for i, home in enumerate(clubs):
                for j, away in enumerate(clubs):
                    if i != j:
                        day = date(year, 8, 3) + timedelta(int(rng.integers(0, 250)))
                        rows.append([year, day.isoformat(), div, home, away, int(np.clip(rng.integers(-2, 4), -3, 3)), float(rng.normal()) if div != 'austria' else None])
        for i in range(6):
            for one, two in (('E0', 'SP1'), ('SP1', 'austria'), ('E0', 'austria')):
                day = date(year, 6, 27) if i == 0 else date(year, 9, 1) + timedelta(int(rng.integers(0, 200)))
                rows.append([year, day.isoformat(), 'Champions League', f'{DIVISIONS[one]}:{one}{i}', f'{DIVISIONS[two]}:{two}{5-i}', int(rng.integers(-3, 4)), None, 'nominal'])
        seasons[str(year)] = rows
    return seasons


def stored(seasons):
    with tempfile.NamedTemporaryFile('w', suffix='.json') as file:
        file.write(json.dumps(seasons))
        file.flush()
        return sealed.Seasons(file.name)


def thirds(rows):
    """A valid split of each division's clubs, in the order of their names."""
    rosters = defaultdict(set)
    for q in rows:
        if len(q) == 7:
            rosters[q[2]] |= {q[3], q[4]}
    return {c: 0 if i < len(clubs) // 3 else 2 if i >= len(clubs) - len(clubs) // 3 else 1 for clubs in rosters.values() for i, c in enumerate(sorted(clubs))}


class ForecastTests(unittest.TestCase):
    def test_changing_later_results_changes_no_earlier_forecast(self):
        years, cut = range(2000, 2005), date(2004, 11, 1)
        before = invented(years)
        after = json.loads(json.dumps(before))
        for q in after['2004']:
            if q[1] >= cut.isoformat():
                q[5], q[6] = -q[5] or 2, None if q[6] is None else -q[6]
        nine = ('E0', 'E1', 'SP1')
        with mock.patch.object(sealed, 'NINE', nine), mock.patch.object(sealed, 'fit', side_effect=self.settings) as fit:
            one, two = (sealed.forecast(stored(s), 2004) for s in (before, after))
        days = [date.fromisoformat(k[0]) for k in one['keys']]
        # A forecast uses results from before its week, so everything up to the week of the first change must agree.
        week = lambda d: (d - date(2004, 7, 1)).days // 7
        early = np.array([week(d) <= week(cut) for d in days])
        self.assertGreater(early.sum(), 20)
        for name in ('clue', 'base', 'narrow'):
            p, q = np.array(one['p'][name]), np.array(two['p'][name])
            np.testing.assert_array_equal(p[early], q[early])
            self.assertGreater(abs(p[~early] - q[~early]).max(), 1e-3)
        self.assertEqual(one['p']['july'], two['p']['july'])
        self.assertEqual((one['thirds'], one['spreads'], one['settings']), (two['thirds'], two['spreads'], two['settings']))
        # The settings are fitted on results before 10 June only.
        for call in fit.call_args_list:
            net = call.args[0]
            self.assertLess(max(f.day for f in net.fixtures[:net.count]), date(2004, 6, 10))
        with mock.patch.object(sealed, 'TIERS', defaultdict(lambda: 1, E0=1, E1=2, SP1=1)):
            a, b = (sealed.ratings(stored(s), 2004, 10, 20, 1.) for s in (before, after))
        same = [k for k in a if k[0] <= cut]
        self.assertTrue(all(a[k] == b[k] for k in same) and any(a[k] != b[k] for k in a if k[0] > cut))

    def test_the_candidate_uses_the_learned_spreads_and_four_seasons(self):
        with (mock.patch.object(sealed, 'NINE', ('E0', 'E1', 'SP1')), mock.patch.object(sealed, 'fit', side_effect=self.settings),
              mock.patch.object(sealed, 'learn_spreads', return_value={'E0': .5}) as learn, mock.patch.object(sealed, 'weekly', wraps=sealed.weekly) as weekly,
              mock.patch.object(sealed, 'Europe', wraps=sealed.Europe) as july):
            found = sealed.forecast(stored(invented(range(1999, 2005))), 2004)
        self.assertEqual([found['spreads'], weekly.call_args.args[-1], july.call_args.args[-1]], [{'E0': .5}] * 3)
        for call in (learn, weekly, july):
            self.assertEqual({f.season for f, *_ in call.call_args.args[0]}, {2000, 2001, 2002, 2003})

    @staticmethod
    def settings(net):
        return None, None, np.zeros(len(net.location)), 0.


class CutTests(unittest.TestCase):
    """Each result is changed alone, on the last day that may matter and the first that may not."""

    def changed(self, day, call, league=False):
        before = invented(range(2000, 2005))
        year = str(day.year if (day.month, day.day) >= ((7, 1) if league else (6, 10)) else day.year - 1)
        before[year].append([int(year), day.isoformat(), 'E0', 'ENG:E00', 'ENG:E01', 3, None] if league else
                            [int(year), day.isoformat(), 'Champions League', 'ENG:E00', 'ESP:SP10', 3, None, 'nominal'])
        after = json.loads(json.dumps(before))
        after[year][-1][5] = -3
        return call(stored(before)), call(stored(after))

    def test_a_result_never_counts_on_its_own_day(self):
        # The week of 3 November 2004 starts on that Wednesday or later, never before the match.
        start = date(2004, 7, 1) + timedelta(7 * 18)
        def call(seasons):
            past, now, members = seasons.load(2004, True)
            targets = [f for f, *_ in now if f.competition in ('E0', 'Champions League')]
            with mock.patch.object(sealed, 'NINE', ('E0', 'E1', 'SP1')):
                x = np.zeros(12)
                p = sealed.weekly(past, now, targets, members, sealed.TIERS, 2004, x, sealed.learn_spreads(past, members, 2004, sealed.TIERS, x))
            q = sealed.plain(past, now, targets, members, 2004, np.zeros(12), 'clue')
            return [f.day for f in targets], p, q
        for day, first in ((start, start + timedelta(7)), (start - timedelta(1), start)):
            (days, *one), (_, *two) = self.changed(day, call)
            for a, b in zip(one, two):
                moved = [d for d, u, v in zip(days, a, b) if abs(u - v).max() > 1e-9]
                self.assertGreaterEqual(min(moved), first)
                self.assertLess(min(moved), first + timedelta(14))

    def test_settings_and_spreads_stop_before_10_june(self):
        def call(seasons):
            trains, seen, real = [], [], sealed.Domestic
            with (mock.patch.object(sealed, 'NINE', ('E0', 'E1', 'SP1')),
                  mock.patch.object(sealed, 'Domestic', side_effect=lambda train, *a: trains.append(train) or real(train, *a)),
                  mock.patch.object(sealed, 'fit', side_effect=lambda net: seen.append(trains[-1]) or (None, None, np.zeros(len(net.location))))):
                spreads = sealed.forecast(seasons, 2004)['spreads']
            return *seen, spreads
        for day, counts in ((date(2004, 6, 9), True), (date(2004, 6, 10), False)):
            one, two = self.changed(day, call, league=True)
            self.assertEqual([a != b for a, b in zip(one, two)], [counts] * 3)

    def test_the_elo_curve_uses_only_earlier_seasons(self):
        tuning = 10, 20, 1.
        call = lambda seasons: sealed.elo(seasons, (2003, 2004), tuning)
        with mock.patch.object(sealed, 'TIERS', defaultdict(lambda: 1, E1=2)):
            one, two = self.changed(date(2004, 6, 30), call)   # the first matches of 2004/05
        self.assertEqual(one[2003], two[2003])
        early = [k for k in one[2004] if k[:10] <= '2004-06-30']
        self.assertTrue(early and all(one[2004][k] == two[2004][k] for k in early))
        self.assertNotEqual(one[2004], two[2004])
        with mock.patch.object(sealed, 'minimize', return_value=mock.Mock(success=False, x=np.array([2.3, .55, 0]))), self.assertRaises(ArithmeticError):
            call(stored(invented(range(2000, 2005))))


    def test_thirds_run_from_the_strongest_club_to_the_weakest(self):
        seasons = invented(range(2000, 2005))
        for q in (q for rows in seasons.values() for q in rows if q[2] == 'E0'):
            q[5] = 3 if q[3] < q[4] else -3
        with mock.patch.object(sealed, 'NINE', ('E0', 'E1', 'SP1')), mock.patch.object(sealed, 'fit', side_effect=ForecastTests.settings):
            found = sealed.forecast(stored(seasons), 2004)['thirds']
        self.assertEqual([found[f'ENG:E0{i}'] for i in (0, 1, 4, 5)], [0, 0, 2, 2])


class EloTests(unittest.TestCase):
    def test_two_seasons_by_hand(self):
        league = lambda year, day, home, away, margin: [year, day, 'E0', home, away, margin, None]
        rows = {str(y): [] for y in range(2000, 2002)}
        rows['2000'] = [league(2000, '2000-08-01', 'ENG:a', 'ENG:b', 2), [2000, '2000-09-01', 'Champions League', 'ENG:a', 'x:c', -1, None, 'nominal']]
        rows['2001'] = [league(2001, '2001-08-01', 'ENG:b', 'ENG:a', 0)]
        gaps = {k[0].isoformat(): 400 * v for k, v in sealed.ratings(stored(rows), 2001, 10, 20, .85).items()}
        # A 2-0 home win counts twice. The gap before it is only the home advantage of 65.
        first = 10 * 2 * (1 - 1 / (1 + 10**(-65 / 400)))
        second = first + 100 + 65   # an unknown club starts at -100
        moved = 20 * .15 * (0 - 1 / (1 + 10**(-second / 400)))
        a, b = first + moved, -first
        mean = (a + b) / 2
        third = .9 * (b - a) + 65
        self.assertEqual({d: round(g, 9) for d, g in gaps.items()}, {'2000-08-01': 65, '2000-09-01': round(second, 9), '2001-08-01': round(third, 9)})
        self.assertAlmostEqual(mean + .9 * (a - mean) - (mean + .9 * (b - mean)), 65 - third)

    def test_the_published_settings_and_the_side_of_each_chance(self):
        self.assertEqual(sealed.ELO, dict(every=(10, 20, 1.), ours=(15, 10, .85)))
        home, draw, away = sealed.chances([2.3, .55, 0], np.array([1.]))[0]
        self.assertGreater(home, .8)
        self.assertLess(away, .1)
        self.assertAlmostEqual(home + draw + away, 1)


class BuildTests(unittest.TestCase):
    def test_the_seasons_must_hold_exactly_the_published_matches(self):
        rows = invented([2012])
        lines = [','.join([str(q[0]), *q[1:5], *(c[4:-1] if c[4:-1] in ('E0', 'SP1') else '' for c in q[3:5]), 'home', '', '']) for q in rows['2012'] if len(q) == 8]
        same = {c: c for q in rows['2012'] for c in q[3:5]}
        with (tempfile.TemporaryDirectory() as folder, mock.patch.object(sealed, 'LIST', Path(folder) / 'list.csv'),
              mock.patch.object(sealed, 'SCORED', (2012,)), mock.patch.object(sealed, 'NINE', ('E0', 'E1', 'SP1'))):
            def listed(lines):
                sealed.LIST.write_text('\n'.join(['header', *lines]) + '\n')
                sealed.check(stored(rows), same)
            listed(lines)
            for wrong in (lines[1:], [lines[0].replace('home', 'neutral'), *lines[1:]], [lines[0].replace('2012-', '2013-'), *lines[1:]], [lines[0][:-1] + ',awarded', *lines[1:]]):
                with self.assertRaisesRegex(ValueError, 'match list differs'):
                    listed(wrong)
            with self.assertRaisesRegex(ValueError, 'became one'):
                listed([*lines, lines[0]])
            sealed.LIST.write_text('header\n' + lines[0][:-1] + 'yes,\n' + lines[1] + '\n')
            self.assertEqual(sealed.moved(same), ['|'.join(lines[0].split(',')[1:5])])

    def test_serbia_and_montenegro_count_as_one_country(self):
        match = lambda home, away: sealed.abroad(sealed.Fixture(2012, date(2012, 7, 5), 'Europa League', '', home, away, '', '', 'nominal', 'main'))
        self.assertEqual([match('serbia:a', 'montenegro:b'), match('serbia-and-montenegro:a', 'serbia:b'), match('serbia:a', 'croatia:b')], [False, False, True])

    def test_nothing_reads_a_score_before_the_forecasts(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sealed, 'TIER', {'E0': 1}), mock.patch.object(sealed, 'SIZE', {'E0': 2}), mock.patch.object(sealed, 'NEW', Path(folder)):
            def found(goals, blind):
                (sealed.NEW / 'E0-1213.csv').write_text(f'Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,HS,AS\nE0,18/08/2012,a,b,{goals},4,2\n')
                return sealed.football([2012], blind)['E0', 2012]
            self.assertEqual(found('3,0', True), [(date(2012, 8, 18), 'ENG:a', 'ENG:b', 0, None)])
            self.assertEqual([r[3] for r in found('3,0', False)], [3])
            # The blind look never turns a goal into a number, so it can't notice an impossible one.
            self.assertEqual(found('x,y', True), found('3,0', True))
            found('x,y', True)
            self.assertEqual(sealed.gaps([2012]), {'E0-1213.csv': dict(absent=['ENG:b v ENG:a'], without_result=[])})
            with self.assertRaises(ValueError):
                found('x,y', False)

    def test_both_looks_name_the_clubs_of_every_division_alike(self):
        countries = dict(E0='ENG', E1='ENG', SP1='ESP', SP2='ESP', D1='GER', I1='ITA', F1='FRA', P1='POR', N1='NED')
        self.assertEqual(tuple(countries), sealed.NINE)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sealed, 'TIER', dict.fromkeys(countries, 1)), mock.patch.object(sealed, 'NEW', Path(folder)), mock.patch.object(sealed, 'SCORED', (2012,)):
            fetched = lambda path: (f'Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,HS,AS\n{path[-7:-4].strip("/")},18/08/2012,a,b,9,0,4,2\n'.encode(),)
            with mock.patch('research.live.download', side_effect=fetched), mock.patch('time.sleep'), contextlib.redirect_stdout(io.StringIO()):
                sealed.download()
            blind, whole = sealed.football([2012], True), sealed.football([2012])
        for div, name in countries.items():
            clubs = (date(2012, 8, 18), f'{name}:a', f'{name}:b')
            self.assertEqual((blind[div, 2012], whole[div, 2012]), ([(*clubs, 0, None)], [(*clubs, 3, float(np.log(4.5 / 2.5)))]))

    def test_impossible_rows_are_refused(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sealed, 'NEW', Path(folder)):
            for row in ('18/08/2012,a,a,1,0,4,2', '18/08/2013,a,b,1,0,4,2', '18/08/2012,a,b,-1,0,4,2', '18/08/2012,a,b,1,0,4.5,2', '18/08/2012,a,b,1,0,-4,2', '1,a,b,1,0,4,2'):
                (sealed.NEW / 'E0-1213.csv').write_text(f'Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,HS,AS\nE0,{row}\n')
                with self.subTest(row), self.assertRaisesRegex(ValueError, 'row 2'):
                    list(sealed.results(2012, 'E0'))

    @unittest.skipUnless(importlib.util.find_spec('polars'), 'needs polars')
    def test_a_blind_look_at_the_wide_source_leaves_the_scores_unread(self):
        import polars as pl
        row = dict(date=date(2012, 9, 18), full_time='F', competition='UEFA CL', home_ident='a', away_ident='b', home_country='x', away_country='y', level='international', continent='europe')
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sealed, 'SOURCE', Path(folder) / 'games.parquet'):
            pl.DataFrame([row | dict(gh=4, ga=1)]).write_parquet(sealed.SOURCE)
            self.assertEqual([[(r['gh'], r['ga']) for r in sealed.source(2012, 2012, blind)[1]] for blind in (False, True)], [[(4, 1)], [(0, 0)]])
            pl.DataFrame([row]).write_parquet(sealed.SOURCE)   # no score columns at all
            self.assertEqual((len(sealed.source(2012, 2012, True)[1]), len(sealed.fixtures())), (1, 1))

    def test_missing_matches_and_results_are_listed_by_name(self):
        rows = [((f'2012-08-{10 + i}', 'E0', *pair), 0, None) for i, pair in enumerate((a, b) for a in 'abc' for b in 'abc' if a != b)]
        line = lambda day, home, away, goals='1,0': f'E0,{day},{home},{away},{goals}'
        lines = [line(f'{10 + i}/08/2012', *r[0][2:]) for i, r in enumerate(rows)]
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sealed, 'TIER', {'E0': 1}), mock.patch.object(sealed, 'SIZE', {'E0': 3}), mock.patch.object(sealed, 'NEW', Path(folder)):
            def found(lines):
                (sealed.NEW / 'E0-1213.csv').write_text('\n'.join(['Div,Date,HomeTeam,AwayTeam,FTHG,FTAG', *lines]) + '\n')
                return sealed.gaps([2012])
            self.assertEqual(found(lines), {})
            self.assertEqual(found([line('10/08/2012', 'a', 'b', ','), *lines[1:]]), {'E0-1213.csv': dict(absent=['ENG:a v ENG:b'], without_result=['ENG:a v ENG:b'])})
            with mock.patch.object(sealed, 'ALIAS', {'a.': 'a'}):   # another spelling of the same club
                self.assertEqual(found([line('10/08/2012', 'a.', 'b'), *lines[1:]]), {})
            for wrong, reason in (([*lines, lines[0]], 'listed twice'), ([*lines, line('01/12/2012', 'a', 'd', ',')], 'no result'),
                                  # Without its December result this club would first appear in January, and so not count as a member.
                                  ([*lines, line('01/12/2012', 'a', 'd', ','), line('05/01/2013', 'd', 'a')], 'after December'),
                                  # A club that left no trace at all.
                                  ([q for q in lines if ',c,' not in q], 'has 2 clubs')):
                with self.assertRaisesRegex(ValueError, reason):
                    found(wrong)

    def test_a_broken_download_is_not_kept(self):
        with (tempfile.TemporaryDirectory() as folder, mock.patch.object(sealed, 'NEW', Path(folder)), mock.patch.object(sealed, 'SCORED', (2012,)),
              mock.patch('research.live.download', return_value=(b'broken',)), mock.patch.object(sealed, 'results', side_effect=ValueError('Unreadable'))):
            with self.assertRaisesRegex(ValueError, 'Unreadable'):
                sealed.download()
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_a_file_without_results_is_not_kept(self):
        body = b'Div,Date,HomeTeam,AwayTeam,FTHG,FTAG\nE0,18/08/2012,a,b,,\n'
        with (tempfile.TemporaryDirectory() as folder, mock.patch.object(sealed, 'NEW', Path(folder)), mock.patch.object(sealed, 'SCORED', (2012,)),
              mock.patch('research.live.download', return_value=(body,))):
            with self.assertRaisesRegex(ValueError, 'no results'):
                sealed.download()
            self.assertEqual(list(Path(folder).iterdir()), [])
            (Path(folder) / 'E0-1213.csv').write_bytes(body)   # kept by an earlier version
            with self.assertRaisesRegex(ValueError, 'no results'):
                sealed.download()

    def test_the_known_sizes_give_the_published_number_of_league_matches(self):
        total = lambda year: sum(n * (n - 1) for n in (sealed.SMALLER.get((year, d), sealed.SIZE[d]) for d in sealed.NINE))
        self.assertEqual([total(y) for y in sealed.SCORED], [3386] * 2 + [3452] * 5)

    def test_names_join_from_dates_alone(self):
        rows = [r for r in invented([2001])['2001'] if r[2] == 'E0']
        ours = {('E0', 2001): [(date.fromisoformat(r[1]), r[3], r[4]) for r in rows]}
        theirs = {('E0', 2001): [(date.fromisoformat(r[1]) + timedelta(i % 5 == 0), r[3][::-1], r[4][::-1]) for i, r in enumerate(rows)]}
        names, unsure, missing = sealed.identify(ours, theirs)
        self.assertEqual(names, {n[::-1]: n for _, *pair in ours['E0', 2001] for n in pair})
        self.assertFalse(unsure or missing)

    def test_extra_time_counts_as_the_score_after_ninety_minutes(self):
        row = lambda day, home, away, gh, ga, how='F': dict(date=day, gh=gh, ga=ga, full_time=how, competition='UEFA CL', season=2014, home_ident=home, away_ident=away,
                                                            home_country=home, away_country=away)
        uefa = [row(date(2014, 8, 1), 'a', 'b', 2, 0), row(date(2014, 8, 8), 'b', 'a', 4, 1, 'E'),   # level after 90 minutes, so 2-0
                row(date(2014, 9, 1), 'c', 'd', 2, 1, 'E'), row(date(2014, 8, 6), 'Celtic', 'd', 3, 0),
                row(date(2018, 6, 26), 'La Fiorita', 'Lincoln', 0, 2)]   # played at Lincoln's ground
        with mock.patch.object(sealed, 'source', return_value=(defaultdict(list), uefa)), mock.patch.object(sealed, 'SHARED', {}):
            seasons, info = sealed.build({}, 2014, 2014)
        self.assertEqual([(q[3], q[5]) for q in seasons[2014]], [('a:a', 2), ('b:b', 2), ('c:c', 0), ('Lincoln:Lincoln', 2)])
        self.assertEqual(info['notes'], {'second legs with extra time': 1, 'single matches with extra time': 1, 'awarded, left out': 1})

    def test_a_club_at_its_own_ground_is_the_home_side(self):
        final = lambda home, away, day='2012-05-19': sealed.setting(dict(date=date.fromisoformat(day), competition='UEFA CL', home_ident=home, away_ident=away))
        self.assertEqual((final('Bayern', 'Chelsea'), final('Chelsea', 'Bayern'), final('Chelsea', 'Porto')), ('home', 'away', 'neutral'))
        self.assertEqual((final('Drita', 'Coloma', '2018-06-26'), final('Fiorita', 'Lincoln', '2018-06-26'), final('Ajax', 'Porto', '2018-09-26')), ('neutral', 'away', 'home'))


class StepTests(unittest.TestCase):
    """The command line on invented seasons, with made-up chances in place of the fits."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home, self.code, self.public = Path(folder.name), {'code': 1}, set()
        (self.home / 'development.json').write_text(json.dumps(invented(range(2000, 2005))))

        def chance(seasons, year):
            fixtures = [f for f, *_ in seasons.rows(year) if sealed.abroad(f) or sealed.league(f)]
            p = {n: np.random.default_rng([year, i]).dirichlet([4, 3, 3], len(fixtures)).tolist() for i, n in enumerate(('clue', 'base', 'july', 'narrow'))}
            return dict(keys=[[str(k) for k in f.key] for f in fixtures], p=p, thirds=thirds(seasons.data[year]))

        def published(token):
            if token not in self.public:
                raise ValueError('Publish this first')

        for name, value in dict(HOME=self.home, REHEARSED=(2003, 2004), SCORED=(2003, 2004), NINE=('E0', 'E1', 'SP1'), TOP=('E0', 'SP1'), forecast=chance,
                                identity=lambda: self.code, published=published).items():
            self.replace(sealed, name, value)
        self.reproduced, real = mock.Mock(), sealed.scorer

        def scorer():
            module, code, run = real()
            return module, code, lambda: (run(), setattr(module, 'reproduced', self.reproduced))
        self.replace(sealed, 'scorer', scorer)

    def replace(self, module, name, value):
        patch = mock.patch.object(module, name, value)
        patch.start()
        self.addCleanup(patch.stop)

    def step(self, *words, rehearse=True):
        with mock.patch('sys.argv', ['sealed', *map(str, words), *(['--rehearse'] if rehearse else [])]), contextlib.redirect_stdout(io.StringIO()) as out:
            sealed.main()
        return out.getvalue().split()

    def refuses(self, reason, *words, **options):
        with self.assertRaisesRegex(ValueError, reason):
            self.step(*words, **options)

    def sealed(self):
        token, = self.step('prepare')
        for year in (2003, 2004):
            self.assertEqual(self.step('forecast', token, '--year', year)[:2], [str(year), 'sealed'])
        lock, *_ = self.step('seal', token)
        return token, lock, next((self.home / 'rehearsal').iterdir())

    def test_the_seal_holds_every_forecast_and_the_limit_of_the_candidate(self):
        token, lock, folder = self.sealed()
        self.assertEqual((sealed.digest(folder / 'prepared.json'), sealed.digest(folder / 'locked.json')), (token, lock))
        held = json.loads((folder / 'locked.json').read_text())
        self.assertEqual(sorted(held['files']), ['2003.json', '2004.json', 'elo.json'])
        uefa = sealed.frame(sealed.Seasons(self.home / 'development.json'), sealed.load(folder, (2003, 2004))[0], (2003, 2004))[0]
        ours, _, sides = sealed.groups([r[1] for r in uefa])
        most = [sealed.limit(np.array([r[3][i] for r in uefa])[ours], sides[:, ours], np.random.default_rng(sealed.SEED)) for i in (0, 1)]
        self.assertEqual(held['bias'], most[0])
        self.assertNotEqual(*most)
        report = json.loads(' '.join(self.step('score', lock)))
        self.assertEqual(report['bias']['limit'], most[0])

    def test_changed_files_code_and_late_forecasts_are_refused(self):
        token, lock, folder = self.sealed()
        self.refuses('already sealed', 'forecast', token, '--year', 2004)
        self.refuses('Not a season', 'forecast', token, '--year', 2002)
        self.refuses('No run', 'score', token)
        kept = (folder / '2003.json').read_text()
        (folder / '2003.json').write_text(kept.replace('"thirds"', '"Thirds"'))
        self.refuses('Changed forecasts', 'score', lock)
        (folder / '2003.json').write_text(kept)
        self.code = {'code': 2}
        self.refuses('Changed code', 'score', lock)
        self.assertNotEqual(self.step('prepare'), [token])
        self.assertEqual(len(list((self.home / 'rehearsal').glob('*/prepared.json'))), 2)
        self.code = {'code': 1}
        data = self.home / 'development.json'
        kept = data.read_text()
        data.write_text(kept + ' ')
        self.refuses('Changed file: development.json', 'score', lock)
        data.write_text(kept)
        self.reproduced.assert_not_called()
        self.step('score', lock)
        self.reproduced.assert_called_once()

    def test_the_forecasts_must_cover_every_match_once(self):
        token, _, folder = self.sealed()
        path = folder / '2004.json'
        kept = json.loads(path.read_text())
        for change in (lambda v: v['keys'].__setitem__(0, v['keys'][1]), lambda v: (v['keys'].pop(), [p.pop() for p in v['p'].values()])):
            wrong = json.loads(json.dumps(kept))
            change(wrong)
            path.write_text(json.dumps(wrong))
            (folder / 'locked.json').unlink(missing_ok=True)
            self.refuses('do not cover every match once', 'seal', token)
        rows = invented([2004])['2004']
        with self.assertRaisesRegex(ValueError, 'listed twice'):
            stored({'2004': [*rows, [*rows[0][:5], 3, None]]}).rows(2004)

    def test_unsound_forecasts_are_neither_sealed_nor_scored(self):
        token, lock, folder = self.sealed()
        season, ratings = folder / '2004.json', folder / 'elo.json'
        chance = [('p', n) for n in ('clue', 'base', 'july', 'narrow')]
        rows = [(season, lambda v, n=n: v['p'][n]) for _, n in chance] + [(ratings, lambda v, n=n: v[n]['2004']) for n in sealed.ELO]
        cases = [(path, lambda v, f=f, wrong=wrong: f(v).__setitem__(0 if isinstance(f(v), list) else next(iter(f(v))), wrong))
                 for path, f in rows for wrong in ([.5, .5, .5], [1.2, -.1, -.1], [float('nan')] * 3, [.5, .5, 0], [.5, .5], ['0.4', '0.3', '0.3'], [True, 2e-10, 2e-10], [1.00000000025, 2e-10, 2e-10], [1., 2e-10, 2e-10])]
        cases += [(season, lambda v, wrong=wrong: v['thirds'].__setitem__('ENG:E00', wrong)) for wrong in (None, 3, 1, False, '0')]
        cases += [(season, lambda v, wrong=wrong: v.update(thirds=dict.fromkeys(v['thirds'], wrong))) for wrong in (True, 1)]
        cases += [(season, lambda v: v['thirds'].pop('ENG:E00'))]
        for path, change in cases:
            kept = path.read_text()
            wrong = json.loads(kept)
            change(wrong)
            path.write_text(json.dumps(wrong))
            seasons, held = sealed.Seasons(self.home / 'development.json'), sealed.load(folder, (2003, 2004))[0]
            with self.assertRaises(ValueError):
                scoring.judge(seasons, held, (2003, 2004), 9.)
            sealed_before = (folder / 'locked.json').read_bytes()
            (folder / 'locked.json').unlink()
            with self.assertRaises(ValueError):
                self.step('seal', token)
            self.assertFalse((folder / 'locked.json').exists())
            (folder / 'locked.json').write_bytes(sealed_before)
            path.write_text(kept)
        self.step('score', lock)

    def test_the_limit_comes_from_the_forecasts_that_are_hashed(self):
        token, _, folder = self.sealed()
        lock, path = folder / 'locked.json', folder / '2004.json'
        kept, before = json.loads(lock.read_text()), path.read_bytes()
        lock.unlink()

        def swapped(*args):
            path.write_text('{}')
            return kept['bias']
        with mock.patch.object(sealed, 'limit', side_effect=swapped):
            self.step('seal', token)
        self.assertEqual(json.loads(lock.read_text()), kept)
        self.assertEqual(kept['files']['2004.json'], sealed.sha256(before).hexdigest())

    def test_the_manifest_used_is_the_one_that_was_hashed(self):
        token, lock, folder = self.sealed()
        path, real = folder / 'prepared.json', sealed.sha256
        kept = path.read_bytes()

        def swapping(body):
            if body == kept:
                path.write_text('{}')
            return real(body)
        with mock.patch.object(sealed, 'sha256', swapping):
            opened = sealed.opened(self.home / 'rehearsal', 'prepared.json', token)
        self.assertEqual(opened[2], json.loads(kept))
        self.refuses('Changed file: prepared.json', 'score', lock)   # before any season is loaded
        self.reproduced.assert_not_called()

    def test_only_one_process_scores_and_only_the_test_has_a_rehearsal(self):
        _, lock, _ = self.sealed()
        with (self.home / 'rehearsal' / 'scoring.lock').open('w') as hold:
            sealed.fcntl.flock(hold, sealed.fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                self.step('score', lock)
        self.step('score', lock)
        with mock.patch.object(sealed, 'LIST', self.home / 'development.json'), mock.patch.object(sealed, 'football') as football:
            for step in ('list', 'download', 'names'):
                self.refuses('no rehearsal', step)
            for step in ('download', 'names'):
                self.refuses('Publish', step, rehearse=False)
            football.assert_not_called()

    def test_the_real_run_needs_public_hashes_and_scores_once(self):
        token, lock, folder = self.sealed()
        shutil.copytree(self.home / 'rehearsal', self.home / 'test')
        (self.home / 'test' / folder.name / 'locked.json').unlink()
        self.refuses('Publish', 'forecast', token, '--year', 2004, rehearse=False)
        self.public.add(token)
        self.assertEqual(self.step('seal', token, rehearse=False)[0], lock)
        self.refuses('Publish', 'score', lock, rehearse=False)
        self.public.add(lock)
        # The scoring file needs its own published hash, and a repaired one opens the same seal.
        self.refuses('Publish', 'score', lock, rehearse=False)
        self.replace(sealed, 'ROOT', self.home)
        (self.home / 'research').mkdir()
        (self.home / 'research' / 'scoring.py').write_text('def judge(*a):\n    return dict(repaired=True)\n')
        self.public.add(sealed.digest(sealed.ROOT / 'research' / 'scoring.py'))
        self.step('score', lock, rehearse=False)
        # The code that ran is the code that was hashed, not a module imported earlier.
        self.assertEqual(json.loads(next((self.home / 'test').glob('*/result.json')).read_text()), dict(repaired=True, scoring=sealed.digest(sealed.ROOT / 'research' / 'scoring.py')))
        self.refuses('Already scored', 'score', lock, rehearse=False)
        self.reproduced.assert_not_called()

    def test_preparing_needs_public_inputs_and_the_published_matches(self):
        whole = {int(y): rows for y, rows in invented(range(2000, 2006)).items()}
        known = json.dumps({str(y): whole[y] for y in range(2000, 2003)})
        (self.home / 'development.json').write_text(known)
        (self.home / 'list.csv').write_text('header\n')
        for year in sealed.SCORED:
            for div in sealed.NINE:
                (self.home / f'{div}-{year % 100:02d}{year % 100 + 1:02d}.csv').write_text(f'{div} {year}')
        info, hashes, opened = dict(names={'a': 'b'}), {'file': 'hash'}, []
        with (mock.patch.object(sealed, 'LIST', self.home / 'list.csv'), mock.patch.object(sealed, 'NEW', self.home), mock.patch.object(sealed, 'football'),
              mock.patch.object(sealed, 'build', side_effect=lambda *a, blind=False: opened.append(blind) or (whole, info)), mock.patch.object(sealed, 'sources', return_value=hashes),
              mock.patch.object(sealed, 'gaps', return_value={'E0-0304.csv': 1})):
            for value in (sealed.digest(self.home / 'list.csv'), sealed.fingerprint(hashes), sealed.fingerprint(dict(names=info['names'], gaps={'E0-0304.csv': 1}))):
                self.refuses('Publish', 'prepare', rehearse=False)
                self.public.add(value)
            self.assertEqual(opened, [True])   # no score was read while a hash was missing
            self.refuses('match list differs', 'prepare', rehearse=False)
            self.assertFalse((self.home / 'test').exists())
            with mock.patch.object(sealed, 'check'):
                token, = self.step('prepare', rehearse=False)
                start = json.loads(next((self.home / 'test').glob('*/prepared.json')).read_text())
                self.assertEqual(sorted(start['files']), sorted(f'{d}-{y}.csv' for d in sealed.NINE for y in ('0304', '0405')))

                def swapped(*args, **options):   # after the hashes were checked, every input changes on disk
                    for path in (self.home / 'development.json', self.home / 'list.csv', self.home / 'E0-0304.csv'):
                        path.write_text('{}')
                    return whole, info
                with mock.patch.object(sealed, 'build', side_effect=swapped):
                    self.assertEqual(self.step('prepare', rehearse=False), [token])
                (self.home / 'development.json').write_text(known)
                (self.home / 'list.csv').write_text('header\n')
                sealed.league_file(2003, 'E0').unlink()
                with self.assertRaises(FileNotFoundError):
                    self.step('prepare', rehearse=False)
                sealed.league_file(2003, 'E0').write_text('E0 2003')
                whole[2001][0][5] += 1
                self.refuses('development seasons changed', 'prepare', rehearse=False)


    def test_names_come_from_the_files_whose_hashes_were_checked(self):
        for name, value in dict(LIST=self.home / 'list.csv', NAMES=self.home / 'names.json', SOURCE=self.home / 'games.parquet').items():
            self.replace(sealed, name, value)
        source, checked = self.home / 'E2-0304.csv', []
        for path in (sealed.LIST, sealed.SOURCE, source):
            path.write_text('ENG:E00')
        self.replace(sealed, 'sources', lambda: {p.name: sealed.digest(p) for p in (sealed.SOURCE, source, self.home / 'development.json')})

        def published(token):   # everything changes on disk right after the last check
            checked.append(token)
            if len(checked) == 2:
                source.write_text('after')
                (self.home / 'development.json').write_text('{}')
        self.replace(sealed, 'published', published)
        read = lambda: dict(names={'club': sealed.contents(source).decode()}, unsure={}, missing={}, notes={})
        self.replace(sealed, 'joined', lambda: (read(), dict(names=read()['names'], gaps={})))
        out = self.step('names', rehearse=False)
        self.assertEqual(json.loads(sealed.NAMES.read_text())['names'], {'club': 'ENG:E00'})
        self.assertEqual(out[out.index('new'):][:4], ['new', 'Football-Data', 'names', '[]'])   # a club the development seasons had
        self.assertEqual(source.read_text(), 'after')


class JudgeTests(unittest.TestCase):
    def test_each_condition_turns_at_its_published_value(self):
        inf, low = float('inf'), 1e-6
        # Matches, opponent, least lead, whether that lead itself passes, and the bound to stay above.
        table = [('every', 'elo', .005, True, 0), ('every', 'base', .0025, True, 0), ('ours', 'elo', 0, False, -.005), ('ours', 'base', 0, False, -.005),
                 ('direct', 'elo', -inf, True, -.01), ('direct', 'base', -inf, True, -.01)]
        for (matches, opponent, lead, equal, edge), rule in zip(table, scoring.RULE, strict=True):
            self.assertEqual((matches, opponent), rule[:2])
            passes = lambda mean, bound: scoring.holds(mean, bound, *rule[2:])
            self.assertEqual([passes(1, edge + low), passes(1, edge)], [True, False])
            if lead > -inf:
                self.assertEqual([passes(lead + low, 1), passes(lead, 1), passes(lead - low, 1)], [True, equal, False])

    def test_thirds_by_hand(self):
        f = sealed.Fixture(2012, date(2012, 9, 1), 'E0', '', 'a', 'b', 'E0', 'E0', 'nominal', 'main')
        files = {2012: dict(thirds=dict(a=0, b=2)), 2013: dict(thirds=dict(a=0, b=2))}
        rows = [(2012, f, 0, [[.5, .3, .2]]), (2012, f, 1, [[.5, .3, .2]]), (2013, f, 2, [[.5, .3, .2]]), (2013, f, 0, [[.5, .3, .2]])]
        with mock.patch.object(scoring, 'bound', side_effect=lambda v: list(v) if len(v) else None), mock.patch.object(scoring.np, 'mean', side_effect=lambda v: round(sum(v) / len(v), 6) if v else None):
            found = scoring.thirds(files, rows, (2012, 2013), 0)
        # The home side is expected to take 65% of the points. It took 100 and 50, then 0 and 100.
        self.assertEqual((found['strong'], found['weak']), ([10, -15], [-10, 15]))

    def test_the_rehearsal_must_give_the_published_table(self):
        names = 'clue', 'base', 'elo every', 'elo ours'
        report = dict(matches={k: v[0] for k, v in scoring.DEVELOPMENT.items()}, loss={k: dict(zip(names, v[1:])) for k, v in scoring.DEVELOPMENT.items()},
                      thirds=dict(weekly={k: (v, v, v) for k, v in scoring.THIRDS.items()}), passed=True)
        scoring.reproduced(report)
        for path, value in ((('matches', 'ours'), 2525), (('loss', 'every', 'clue'), .9205), (('loss', 'direct', 'elo ours'), 1.), (('thirds', 'weekly', 'weak'), (-.46,)), (('passed',), False)):
            wrong = json.loads(json.dumps(report))
            inner = wrong
            for key in path[:-1]:
                inner = inner[key]
            inner[path[-1]] = value
            with self.assertRaises(ValueError):
                scoring.reproduced(wrong)

    def test_bounds_and_limits(self):
        mean, low, high = scoring.bound([1, 2, 3, 4, 5, 6, 7])
        self.assertAlmostEqual(mean, 4)
        self.assertAlmostEqual(low, 4 - 1.94318 * np.std(range(1, 8), ddof=1) / 7**.5, places=4)
        self.assertAlmostEqual(high - mean, mean - low)

    def test_the_bias_limit_holds_for_sound_forecasts_and_catches_a_shifted_country(self):
        rng = np.random.default_rng(1)
        p = rng.dirichlet([4, 3, 3], 900)
        sides = np.zeros((2, 900))
        sides[0, :300], sides[1, 300:600] = 1, -1
        draw = lambda p: (rng.random(900)[:, None] > np.cumsum(p, 1)[:, :2]).sum(1)
        failed, most = 0, sealed.limit(p, sides, rng, draws=4000)
        for _ in range(100):
            failed += abs(sealed.bias(p, sides)(draw(p)).sum(1)).max() >= most
        self.assertLess(failed, 13)
        largest = [abs(sealed.bias(p, sides)(draw(p)).sum(1)).max() for _ in range(4000)]
        self.assertAlmostEqual(np.mean(np.array(largest) >= most), .05, delta=.015)
        true = p.copy()
        true[:300] = np.array([.1, .2, .7])
        gaps = sealed.bias(p, sides)(draw(true))
        self.assertLess(gaps.sum(1)[0], -most)
        # The same error in every season stands out with seasons as units, and luck doesn't.
        self.assertEqual(scoring.by_season(gaps, np.arange(900) % 7), 2 / 128)
        self.assertGreater(scoring.by_season(sealed.bias(p, sides)(draw(p)), np.arange(900) % 7), .05)
        # A country without any error doesn't hide the others.
        self.assertEqual(scoring.by_season(np.vstack([gaps[:1], np.zeros((1, 900))]), np.arange(900) % 7), 2 / 128)

    def test_the_published_conditions(self):
        """A better forecast passes every lead, an equal one doesn't, and each opponent faces the matches it was tuned for."""
        scored, rows = (2012, 2013, 2014), {}
        for year in scored:
            rows[str(year)] = []
            for i in range(900):
                one, two = (('E0', 'ENG'), ('SP1', 'ESP')) if i % 3 == 0 else (('E0', 'ENG'), ('austria', 'austria')) if i % 3 == 1 else (('austria', 'austria'), ('norway', 'norway'))
                rows[str(year)].append([year, (date(year, 9, 1) + timedelta(i // 5)).isoformat(), 'Champions League', f'{one[1]}:{i}', f'{two[1]}:{i}x', 0, None, 'nominal'])
                for (div, land), club in ((one, f'{one[1]}:{i}'), (two, f'{two[1]}:{i}x')):
                    rows[str(year)].append([year, date(year, 8, 1).isoformat(), div, club, f'{land}:rest {div}', 0, None])
        kept = []

        def world(sharp, most=99., moved=(), weekly=(-1., 1.)):
            rng, data, sealed_files = np.random.default_rng(2), json.loads(json.dumps(rows)), dict(elo=dict(every={}, ours={}))
            for year in scored:
                games = [q for q in data[str(year)] if len(q) == 8]
                true = rng.dirichlet([2, 1.5, 1.5], len(games))
                for q, p in zip(games, true):
                    q[5] = (1, 0, -1)[int(rng.choice(3, p=p))]
                flat = (true + 1) / 4 if sharp else true
                clue, other = ({'|'.join(q[1:5]): p for q, p in zip(games, values.tolist())} for values in (true, flat))
                keys = [list(map(str, f.key)) for f, *_ in stored(data).rows(year) if sealed.abroad(f) or sealed.league(f)]
                clue, simple = ([found.get('|'.join(k), [.4, .3, .3]) for k in keys] for found in (clue, other))
                sealed_files[year] = dict(keys=keys, thirds=thirds(data[str(year)]), p=dict(clue=clue, base=simple, july=simple, narrow=simple))
                for name in ('every', 'ours'):
                    sealed_files['elo'][name][str(year)] = other
            with mock.patch.object(sealed, 'TOP', ('E0', 'SP1')), mock.patch.object(scoring, 'thirds', side_effect=lambda *a: {k: (0., *(weekly if a[-1] == 0 else (-9., 9.))) for k in range(3)}):
                kept[:] = data, sealed_files
                return scoring.judge(stored(data), sealed_files, scored, most, moved)
        good, same = world(True), world(False)
        self.assertEqual(good['matches'], dict(every=2700, ours=1800, direct=900))
        self.assertTrue(all(c['passed'] for c in good['conditions']))
        self.assertEqual([c['passed'] for c in same['conditions']], [False] * 4 + [True] * 2)
        self.assertEqual([c['opponent'] for c in good['conditions']], ['elo every', 'base', 'elo ours', 'base', 'elo ours', 'base'])
        self.assertFalse(same['passed'])
        self.assertTrue(good['passed'])
        # The bias limit alone can fail the test.
        strict = world(True, most=1e-6)
        self.assertTrue(all(c['passed'] for c in strict['conditions']))
        self.assertFalse(strict['passed'])
        self.assertEqual([c['lead'] for c in good['conditions']], [c['unmoved'] for c in good['conditions']])
        # So can the thirds, at two points.
        self.assertEqual([world(True, weekly=w)['passed'] for w in ((-1.999, 1.999), (-2., 1.), (-1., 2.))], [True, False, False])
        # Draws count towards the bias limit like the countries do.
        only_draws = np.zeros((3, 1800))
        only_draws[2, 0] = 5
        with mock.patch.object(sealed, 'bias', return_value=lambda y: only_draws):
            self.assertEqual([world(True, most=m)['passed'] for m in (5.1, 4.9)], [True, False])
        # Without the matches moved abroad the leads change, and the decision still uses all of them.
        fewer = world(True, moved={'|'.join((q[1], q[2], q[3], q[4])) for y in rows.values() for q in y[:400] if len(q) == 8})
        self.assertEqual([c['lead'] for c in fewer['conditions']], [c['lead'] for c in good['conditions']])
        self.assertTrue(all(c['lead'] != c['unmoved'] for c in fewer['conditions']))
        self.assertEqual(good['bias']['gaps'].keys(), {'E0', 'SP1', 'draws'})
        # Draws by hand, from the candidate's chances and not those of `base`.
        data, files = kept
        chance = {(year, *k): p[1] for year in scored for k, p in zip(files[year]['keys'], files[year]['p']['clue'])}
        clue = [(q[5] == 0, chance[year, *q[1:5]]) for year in scored for q in data[str(year)] if len(q) == 8 and q[3][:3] == 'ENG']
        by_hand = sum(drawn - p for drawn, p in clue) / sum(p * (1 - p) for _, p in clue)**.5
        self.assertAlmostEqual(good['bias']['gaps']['draws'], by_hand)


if __name__ == '__main__':
    unittest.main()
