from dataclasses import replace
from datetime import date
from math import log
import unittest
from unittest import mock

import numpy as np

from model.inputs import Fixture
from research import europe
from research.domestic import Domestic, conditional
from research.europe import Europe, learn_spreads, weekly
from research.known import members
from research.weekly import probabilities


TIERS = {'A1': 1, 'A2': 2, 'B1': 1}


def season(year, rng):
    rows, clubs = [], {d: [f'{d[0]}AA:{d}{i}' for i in range(6)] for d in TIERS}
    for d, names in clubs.items():
        for i, home in enumerate(names):
            for j, away in enumerate(names):
                if i != j:
                    f = Fixture(year, date(year, 8 + (i + j) % 4, 1 + (5*i + j) % 27), d, '', home, away, d, d, 'nominal', 'main')
                    rows.append((f, int(np.clip(j - i + rng.integers(-2, 3), -3, 3)), log(1.1 + rng.random())))
    for i in range(6):
        home = clubs['A2' if i == 5 else 'A1'][i]
        f = Fixture(year, date(year, 10, 2 + i), 'Champions League', '', home, clubs['B1'][5 - i], 'A2' if i == 5 else 'A1', 'B1', 'nominal', 'main')
        rows.append((f, int(rng.integers(-3, 4)), None))
    f = Fixture(year, date(year, 10, 20), 'Champions League', '', clubs['A1'][0], clubs['A1'][1], 'A1', 'A1', 'nominal', 'main')
    rows.append((f, 1, None))
    return sorted(rows, key=lambda r: (r[0].day, r[0].key))


class EuropeTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(1)
        self.train = [r for y in (2001, 2002, 2003) for r in season(y, rng)]
        self.season = season(2004, rng)
        self.targets = [f for f, *_ in self.season]
        self.members = members(self.train + self.season)
        self.x = np.zeros(12)

    def net(self, **options):
        return Europe(self.train, self.targets, self.members, 2004, TIERS, **options)

    def test_without_its_changes_it_is_clue(self):
        clue = Domestic(self.train, self.targets, self.members, 2004, TIERS, 'clue')
        np.testing.assert_allclose(probabilities(self.net(countries=False), self.x), probabilities(clue, self.x), atol=1e-12)

    def test_both_tiers_of_a_country_share_one_effect_in_uefa_matches_against_other_countries(self):
        net = self.net()
        column = {c: net.design[:, net.index['abroad', c]].toarray().ravel() for c in ('AAA', 'BAA')}
        for i, f in enumerate(net.fixtures):
            abroad = f.home[:3] != f.away[:3]
            self.assertEqual((column['AAA'][i], column['BAA'][i]), (1, -1) if abroad else (0, 0))
        self.assertTrue(any(f.home_division == 'A2' for f in np.array(net.fixtures, object)[column['AAA'] == 1]))

    def test_the_effect_is_as_large_as_the_fitted_deviation_of_single_clubs(self):
        net, x = self.net(), self.x.copy()
        x[4] = 1.5
        scale = net.prior(x)[2]
        self.assertAlmostEqual(scale[net.index['abroad', 'AAA']], np.exp(net.settings(x)[4]))
        self.assertAlmostEqual(scale[net.index['abroad', 'AAA']], scale[net.index['europe', 'AAA:A10']])

    def test_a_learned_spread_scales_the_clubs_of_its_division_only(self):
        plain, net = self.net(), self.net(spreads={'A1': .5})
        ratio = net.prior(self.x)[2] / plain.prior(self.x)[2]
        for key, i in net.index.items():
            self.assertAlmostEqual(ratio[i], .5 if key[0] == 'club' and self.members[key[1:]] == 'A1' else 1)

    def test_weekly_forecasts_use_the_spreads_and_the_effect(self):
        abroad = [f for f in self.targets if f.home[:3] != f.away[:3]]
        run = lambda spreads, countries: weekly(self.train, self.season, abroad, self.members, TIERS, 2004, self.x, spreads, countries)
        plain = run({}, True)
        self.assertGreater(abs(run({'A1': .5}, True) - plain).max(), 1e-3)
        self.assertGreater(abs(run({}, False) - plain).max(), 1e-4)

    def test_one_step_of_the_spreads_matches_a_direct_calculation(self):
        with mock.patch.object(europe, 'STEPS', 1):
            found = learn_spreads(self.train, self.members, 2004, TIERS, self.x)
        net = Europe(self.train, [], self.members, 2004, TIERS)
        state, precision, _ = conditional(net, self.x)
        a, mean, scale = net.prior(self.x)
        a, cover = a.toarray(), np.linalg.inv(precision.toarray())
        for division in TIERS:
            rows = [net.index['club', y, c] for (y, c), d in net.membership.items() if d == division and y < 2004]
            size = sum(((a[i] @ state - mean[i])**2 + a[i] @ cover @ a[i]) / scale[i]**2 for i in rows)
            self.assertAlmostEqual(found[division], np.sqrt((europe.STRENGTH + size) / (europe.STRENGTH + len(rows))), places=6)

    def test_spreads_ignore_the_season_being_forecast(self):
        changed = [(f, -g, None if s is None else -s) for f, g, s in self.season]
        found = [learn_spreads(self.train + now, self.members, 2004, TIERS, self.x) for now in ([], self.season, changed)]
        self.assertEqual(found[0], found[1])
        self.assertEqual(found[0], found[2])

    def test_a_forecast_never_uses_a_result_from_its_own_week_or_later(self):
        first = next(i for i, f in enumerate(self.targets) if f.day > date(2004, 9, 30))
        self.season[first] = (replace(self.targets[first], day=date(2004, 9, 30)), 3, 2.)
        targets, spreads = [f for f, *_ in self.season], {'A1': .9, 'B1': 1.1}
        run = lambda season: weekly(self.train, season, targets, self.members, TIERS, 2004, self.x, spreads)
        week = np.array([(f.day - date(2004, 7, 1)).days // 7 for f in targets])
        # 30 September begins week 13. Changing that whole week must leave its own forecasts alone.
        changed = [(f, -g, None if s is None else -s) if w >= 13 else (f, g, s) for (f, g, s), w in zip(self.season, week, strict=True)]
        p, q = run(self.season), run(changed)
        self.assertGreater((week == 13).sum(), 5)
        np.testing.assert_array_equal(p[week <= 13], q[week <= 13])
        self.assertGreater(abs(p[week == 14] - q[week == 14]).max(), 1e-3)
        np.testing.assert_allclose(p.sum(1), 1)

    def test_club_lists_come_from_the_caller(self):
        short = {k: d for k, d in self.members.items() if k != (2004, 'BAA:B13')}
        with self.assertRaisesRegex(ValueError, 'BAA:B13 is not listed'):
            weekly(self.train, self.season, self.targets, short, TIERS, 2004, self.x, {})


if __name__ == '__main__':
    unittest.main()
