from collections import defaultdict
from datetime import date, timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import numpy as np

from research import sealed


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

    @staticmethod
    def settings(net):
        return None, None, np.zeros(len(net.location)), 0.


class BuildTests(unittest.TestCase):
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
                row(date(2014, 9, 1), 'c', 'd', 2, 1, 'E'), row(date(2014, 8, 6), 'Celtic', 'd', 3, 0)]
        with mock.patch.object(sealed, 'source', return_value=(defaultdict(list), uefa)), mock.patch.object(sealed, 'SHARED', {}):
            seasons, info = sealed.build({}, 2014, 2014)
        self.assertEqual([(q[3], q[5]) for q in seasons[2014]], [('a:a', 2), ('b:b', 2), ('c:c', 0)])
        self.assertEqual(info['notes'], {'second legs with extra time': 1, 'single matches with extra time': 1, 'awarded, left out': 1})

    def test_a_club_at_its_own_ground_is_the_home_side(self):
        final = lambda home, away, day='2012-05-19': sealed.setting(dict(date=date.fromisoformat(day), competition='UEFA CL', home_ident=home, away_ident=away))
        self.assertEqual((final('Bayern', 'Chelsea'), final('Chelsea', 'Bayern'), final('Chelsea', 'Porto')), ('home', 'away', 'neutral'))
        self.assertEqual((final('Drita', 'Coloma', '2018-06-26'), final('Fiorita', 'Lincoln', '2018-06-26'), final('Ajax', 'Porto', '2018-09-26')), ('neutral', 'away', 'home'))


class JudgeTests(unittest.TestCase):
    def test_bounds_and_limits(self):
        mean, low, high = sealed.bound([1, 2, 3, 4, 5, 6, 7])
        self.assertAlmostEqual(mean, 4)
        self.assertAlmostEqual(low, 4 - 1.94318 * np.std(range(1, 8), ddof=1) / 7**.5, places=4)
        self.assertAlmostEqual(high - mean, mean - low)

    def test_the_bias_limit_holds_for_sound_forecasts_and_catches_a_shifted_country(self):
        rng = np.random.default_rng(1)
        p = rng.dirichlet([4, 3, 3], 900)
        sides = np.zeros((2, 900))
        sides[0, :300], sides[1, 300:600] = 1, -1
        failed = 0
        for _ in range(100):
            gaps, limit = sealed.bias(p, (rng.random(900)[:, None] > np.cumsum(p, 1)[:, :2]).sum(1), sides, rng, draws=400)
            failed += abs(gaps).max() >= limit
        self.assertLess(failed, 13)
        true = p.copy()
        true[:300] = np.array([.1, .2, .7])
        gaps, limit = sealed.bias(p, (rng.random(900)[:, None] > np.cumsum(true, 1)[:, :2]).sum(1), sides, rng, draws=400)
        self.assertLess(gaps[0], -limit)

    def test_the_published_conditions(self):
        """A better forecast passes every lead, an equal one doesn't, and each opponent faces the matches it was tuned for."""
        rng, scored, rows, files = np.random.default_rng(2), (2012, 2013, 2014), {}, {}
        for year in scored:
            rows[str(year)] = []
            for i in range(900):
                one, two = (('E0', 'ENG'), ('SP1', 'ESP')) if i % 3 == 0 else (('E0', 'ENG'), ('austria', 'austria')) if i % 3 == 1 else (('austria', 'austria'), ('norway', 'norway'))
                rows[str(year)].append([year, (date(year, 9, 1) + timedelta(i // 5)).isoformat(), 'Champions League', f'{one[1]}:{i}', f'{two[1]}:{i}x', 0, None, 'nominal'])
                for (div, land), club in ((one, f'{one[1]}:{i}'), (two, f'{two[1]}:{i}x')):
                    rows[str(year)].append([year, date(year, 8, 1).isoformat(), div, club, f'{land}:rest {div}', 0, None])
        def world(sharp):
            data, sealed_files = json.loads(json.dumps(rows)), dict(elo=dict(every={}, ours={}))
            for year in scored:
                games = [q for q in data[str(year)] if len(q) == 8]
                true = rng.dirichlet([2, 1.5, 1.5], len(games))
                for q, p in zip(games, true):
                    q[5] = (1, 0, -1)[int(rng.choice(3, p=p))]
                keys = [[q[1], q[2], q[3], q[4]] for q in games]
                flat = (true + 1) / 4 if sharp else true
                sealed_files[year] = dict(keys=keys, thirds={}, p=dict(clue=true.tolist(), base=flat.tolist(), july=flat.tolist(), narrow=flat.tolist()))
                for name in ('every', 'ours'):
                    sealed_files['elo'][name][str(year)] = {'|'.join(k): p for k, p in zip(keys, flat.tolist())}
            with mock.patch.object(sealed, 'thirds', return_value={k: (0., -1., 1.) for k in range(3)}):
                return sealed.judge(stored(data), sealed_files, scored)
        good, same = world(True), world(False)
        self.assertEqual(good['matches'], dict(every=2700, ours=1800, direct=900))
        self.assertTrue(all(c['passed'] for c in good['conditions']))
        self.assertEqual([c['passed'] for c in same['conditions']], [False] * 4 + [True] * 2)
        self.assertEqual([c['opponent'] for c in good['conditions']], ['elo every', 'base', 'elo ours', 'base', 'elo ours', 'base'])
        self.assertFalse(same['passed'])


if __name__ == '__main__':
    unittest.main()
