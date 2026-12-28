from datetime import date
from math import log
import unittest

import numpy as np

from model.inputs import Fixture
from research.domestic import Domestic, conditional
from research.europe import Europe, learn_spreads, weekly
from research.weekly import probabilities


TIERS = {'A1': 1, 'B1': 1}


def season(year, rng):
    rows, clubs = [], {d: [f'{d[0]}AA:{i}' for i in range(6)] for d in TIERS}
    for d, names in clubs.items():
        for i, home in enumerate(names):
            for j, away in enumerate(names):
                if i != j:
                    f = Fixture(year, date(year, 8 + (i + j) % 4, 1 + (5*i + j) % 27), d, '', home, away, d, d, 'nominal', 'main')
                    rows.append((f, int(np.clip(j - i + rng.integers(-2, 3), -3, 3)), log(1.1 + rng.random())))
    for i in range(6):
        f = Fixture(year, date(year, 10, 2 + i), 'Champions League', '', clubs['A1'][i], clubs['B1'][5 - i], 'A1', 'B1', 'nominal', 'main')
        rows.append((f, int(rng.integers(-3, 4)), None))
    return sorted(rows, key=lambda r: (r[0].day, r[0].key))


class EuropeTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(1)
        self.train = [r for y in (2001, 2002, 2003) for r in season(y, rng)]
        self.season = season(2004, rng)
        self.targets = [f for f, *_ in self.season]
        self.members = {(f.season, c): d for f, *_ in self.train + self.season
                        for c, d in ((f.home, f.home_division), (f.away, f.away_division))}
        self.x = np.zeros(12)

    def net(self, **options):
        return Europe(self.train, self.targets, self.members, 2004, TIERS, **options)

    def test_without_its_changes_it_is_clue(self):
        clue = Domestic(self.train, self.targets, self.members, 2004, TIERS, 'clue')
        np.testing.assert_allclose(probabilities(self.net(countries=False), self.x), probabilities(clue, self.x), atol=1e-12)

    def test_country_effect_is_for_uefa_matches_only_and_adds_uncertainty(self):
        net = self.net()
        rows = np.flatnonzero(net.design[:, net.index['abroad', 'AAA']].toarray().ravel())
        self.assertEqual({net.fixtures[i].competition for i in rows}, {'Champions League'})
        gap = lambda n: np.array([1. if k[0] == 'division' and k[1:] == (2004, 'A1') else -1. if k[0] == 'division' and k[1:] == (2004, 'B1')
                                  else 0. for k in n.index])
        size = lambda n: gap(n) @ np.linalg.solve(conditional(n, self.x)[1].toarray(), gap(n))
        self.assertGreater(size(net), size(self.net(countries=False)))

    def test_spreads_follow_the_clubs_and_use_only_earlier_seasons(self):
        net = self.net()
        found = learn_spreads(net, self.x)
        self.assertEqual(set(found), set(TIERS))
        self.assertTrue(all(.3 < v < 3 for v in found.values()))
        flat = [(f, 0 if f.competition == 'B1' else g, s) for f, g, s in self.train]
        other = learn_spreads(Europe(flat, self.targets, self.members, 2004, TIERS), self.x)
        self.assertLess(other['B1'] / other['A1'], found['B1'] / found['A1'])

    def test_a_forecast_never_uses_a_result_from_its_own_week_or_later(self):
        spreads = {'A1': .9, 'B1': 1.1}
        p = weekly(self.train, self.season, self.targets, TIERS, 2004, self.x, spreads)
        cut = date(2004, 9, 30)
        changed = [(f, -g if f.day >= cut else g, s) for f, g, s in self.season]
        q = weekly(self.train, changed, self.targets, TIERS, 2004, self.x, spreads)
        early = np.array([f.day < cut for f in self.targets])
        np.testing.assert_array_equal(p[early], q[early])
        self.assertGreater(abs(p[~early] - q[~early]).max(), 1e-3)
        np.testing.assert_allclose(p.sum(1), 1)


if __name__ == '__main__':
    unittest.main()
