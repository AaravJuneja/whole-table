# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

from datetime import date
import json
from unittest import TestCase

from model.inputs import Fixture
from .historical_placement import audit, load, placing


def fixture(year, home, away, number, competition, *, phase='main'):
    return Fixture(year, date(year, 8, 1), competition, '', f'{home}:{number}', f'{away}:{number}', home, away, 'nominal', phase)


class HistoricalSchedule(TestCase):
    def test_two_clubs_keep_each_link_connected(self):
        top = [d for d in placing.OURS if d not in placing.PAIRS]
        fixtures = [fixture(2023, home, away, club, 'Champions League')
                    for home, away in zip(top, top[1:]) for club in range(3)]
        fixtures += [fixture(2023, low, high, club, cup)
                     for (low, high), cup in zip(placing.PAIRS.items(), ('FA Cup', 'Copa del Rey')) for club in range(2)]
        # More than one club contributes: a third unevenly shared link breaks the leading-club tie.
        fixtures += [Fixture(2022, date(2022, 8, 1), f.competition, f.stage, f.home, f.away,
                             f.home_division, f.away_division, f.venue, f.phase) for f in fixtures if f.home.endswith(':0')]
        report = audit([(f, 0, None) for f in fixtures])
        self.assertTrue(report['passed'])
        self.assertEqual(report['cross_tier_cups'][2023], {'E1': 2, 'SP2': 2})

        fixtures = [f for f in fixtures if f.competition != 'Copa del Rey']
        fixtures.append(fixture(2023, 'SP2', 'SP1', 0, 'Champions League', phase='qualifying'))
        report = audit([(f, 0, None) for f in fixtures])
        self.assertFalse(report['passed'])
        self.assertFalse(report['connected'])

    def test_summer_completion_keeps_its_season_and_qualifiers_can_start_in_june(self):
        matches = [[year, f'{year}-08-01', division, '', f'{division}:0', f'{division}:1', division, division, 'nominal', 'main', 0, 0.0]
                   for year in range(2019, 2024) for division in placing.OURS]
        summer = [2019, '2020-08-23', 'Champions League', '', 'D1:0', 'F1:0', 'D1', 'F1', 'neutral', 'main', 1, None]
        june = [2023, '2023-06-27', 'Champions League', '', 'A', 'B', '', '', 'neutral', 'qualifying', 0, None]
        data = dict(matches=[*matches, summer, june], tiers={}, settings=[], cover=[], centers={})
        rows, *_ = load(json.dumps(data))
        self.assertEqual((rows[-2][0].season, rows[-2][0].day), (2019, date(2020, 8, 23)))
        self.assertEqual(rows[-1][0].phase, 'qualifying')
        summer[0] = 2021
        with self.assertRaisesRegex(ValueError, 'Unexpected fixture date'):
            load(json.dumps(data))
