# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

from datetime import date
import json
from pathlib import Path
import unittest

import numpy as np

from model.inputs import Fixture
from model.placement import read_json, slug
from research import live, placing, ranking, ranking_gate


SITE = live.ROOT / 'site'


def fixture(competition, home, away, divisions=None, day=date(2026, 9, 1), season=2026, venue='nominal'):
    return Fixture(season, day, competition, '', home, away, *(divisions or (competition, competition)), venue, 'main')


class Matches(unittest.TestCase):
    def setUp(self):
        self.rows = [(fixture('E0', 'ENG:arsenal', 'ENG:chelsea', season=2025), 1, .1), (fixture('E0', 'ENG:arsenal', 'ENG:chelsea'), 1, .2),
                     (fixture('E1', 'ENG:Charlton', 'ENG:millwall'), 0, None), (fixture('austria', 'austria:lask', 'austria:Wien'), 2, None),
                     (fixture('Europa League', 'austria:lask', 'ENG:chelsea', ('austria', 'E0')), -1, None)]
        self.list = [dict(competition=name, home=home, away=away, date=day, home_goals=str(a), away_goals=str(b), venue='nominal') for name, home, away, day, a, b in (
            ('Premier League', 'ENG:arsenal', 'ENG:chelsea', '2026-09-01', 2, 1), ('Championship', 'ENG:charltonathletic', 'ENG:millwall', '2026-09-01', 0, 0),
            ('Europa League', 'AUT:lask', 'ENG:chelsea', '2026-09-01', 0, 1))]

    def replaced(self):
        return ranking.replaced(self.rows, 2026, self.list, {('E0', 'ENG:arsenal', 'ENG:chelsea'): .2})

    def test_the_same_list_gives_the_same_rows(self):
        key = lambda row: str(row)
        self.assertEqual(sorted(self.replaced(), key=key), sorted(self.rows, key=key))

    def test_new_scores_join_and_other_leagues_stay(self):
        self.list.append(self.list[0] | {'home': 'ENG:chelsea', 'away': 'ENG:arsenal', 'date': '2026-12-30', 'home_goals': '7'})
        new = self.replaced()
        self.assertEqual(new[-1], (fixture('E0', 'ENG:chelsea', 'ENG:arsenal', day=date(2026, 12, 30)), 3, None))
        self.assertEqual(len(new), len(self.rows) + 1)

    def test_only_our_matches_scores_and_shots_start_a_new_fit(self):
        first = ranking.fingerprint(ranking.match_keys(self.rows, 2026))
        for i, changes in ((0, False), (1, True), (2, True), (3, False), (4, True)):
            for new in ((3, self.rows[i][2]), (self.rows[i][1], .5)):
                rows = list(self.rows)
                rows[i] = rows[i][0], *new
                self.assertEqual(ranking.fingerprint(ranking.match_keys(rows, 2026)) != first, changes)

    def test_an_unknown_club_stops_the_update(self):
        self.list[2]['home'] = 'AUT:nobody'
        with self.assertRaises(KeyError):
            self.replaced()


class Publication(unittest.TestCase):
    def table(self, value, manifest='one'):
        return {'model': {'inputManifest': manifest}, 'divisions': [{'id': 'one', 'name': 'One', 'whole': {'value': value}}]}

    def test_two_local_moves_can_add_up_to_a_large_public_move(self):
        live, first, second = (self.table(v) for v in (.5, .52, .54))
        self.assertEqual(ranking_gate.approval(first, [live]), (None, {}))
        self.assertEqual(ranking_gate.approval(second, [first]), (None, {}))
        token, moves = ranking_gate.approval(second, [live, first])
        self.assertIsNotNone(token)
        self.assertEqual(moves, {'One': 4.0})
        self.assertEqual(ranking_gate.approval(self.table(.53), [live]), (None, {}))

    def test_a_timed_out_deployment_can_be_live(self):
        live, pending, retry = self.table(.5), self.table(.54), self.table(.5, 'next')
        token, moves = ranking_gate.approval(retry, [live, pending])
        self.assertIsNotNone(token)
        self.assertEqual(moves, {'One': -4.0})
        self.assertEqual(ranking_gate.approval(retry, [live, pending, retry]), (token, moves))

    def test_approval_is_for_the_specific_fit_and_baseline(self):
        live, candidate = self.table(.5), self.table(.54)
        token, _ = ranking_gate.approval(candidate, [live])
        self.assertNotEqual(token, ranking_gate.approval(self.table(.54, 'different shots'), [live])[0])
        self.assertNotEqual(token, ranking_gate.approval(candidate, [self.table(.49)])[0])


class Checks(unittest.TestCase):
    def result(self, start=10., move=20., more=100., z=1., left=3):
        i = placing.OURS.index('SP2')
        moves = np.zeros(9)
        moves[i] = move
        cuts = {f'cut:club:{slug(code)}': dict(label=f'{code} most linked clubs', tied_clubs=['ESP:girona'], direct_after_cut={'SP2': {'matches': left}}) for code in placing.OURS}
        return dict(starting={'SP2|1': start, 'SP2|-1': -1., 'E0|1': 99.}, removed={'cut:club:sp1': (moves.tolist(), [more] * 9)},
                    second_tiers={'SP2': dict(matches=4, points=2.5, forecast=2., z=z)}, ledger={'cuts': cuts})

    def failed(self, **changes):
        return [c['id'] for c in ranking.division_checks(self.result(**changes), 'SP2', {'ESP:girona': 'Girona'}) if c['status'] != 'pass']

    def test_the_limits_are_the_published_ones(self):
        self.assertEqual(self.failed(start=25., move=1000., more=1000**2 / 3.24**2, z=-2.24), [])
        self.assertEqual(self.failed(move=15., more=0.), [])
        self.assertEqual(self.failed(start=-25.1), ['starting-strength'])
        self.assertEqual(self.failed(left=0), ['direct-links'])
        self.assertEqual(self.failed(move=-15.1, more=-1.), ['link-removal'])
        self.assertEqual(self.failed(move=100., more=100**2 / 3.26**2), ['link-removal'])
        self.assertEqual(self.failed(z=2.25), ['calibration-cup'])
        self.assertEqual(self.failed(z=None), ['calibration-cup'])

    def test_a_check_names_the_clubs_it_removed(self):
        value = ranking.division_checks(self.result(move=-20.), 'SP2', {'ESP:girona': 'Girona'})[2]['values'][0]
        self.assertEqual((value['label'], value['value']), ('Shift closest to the limit, without Girona', '−20.0 Elo, 2.0 times the expected size'))

    def test_the_page_shows_the_removal_nearest_its_limit(self):
        result = self.result(move=100., more=100.**2)
        result['removed']['cut:club:e0'] = ([30.] * 9, [(30 / 3.) ** 2] * 9)
        found = ranking.division_checks(result, 'SP2', {'ESP:girona': 'Girona'})[2]
        self.assertEqual((found['status'], found['values'][0]['value']), ('pass', '+30.0 Elo, 3.0 times the expected size'))


class Files(unittest.TestCase):
    def test_each_season_file_agrees_with_the_published_table(self):
        record = (live.ROOT / 'EXPERIMENTS.md').read_text().split('### The three real seasons, result of 29 December 2026')[1].split('**The checks.**')[0]
        for season in ('2024/25', '2025/26', '2026/27'):
            table = record.split(f'**{season}')[1].split('\n**')[0]
            data = read_json(SITE / f'season-{season[:4]}.json')
            names = {row['id']: row['name'].replace('Segunda', 'Segunda División') for row in data['divisions']}
            for row in data['divisions']:
                whole, rank = row['whole'], row['rank']
                clear = {names[p['b' if p['a'] == row['id'] else 'a']] for p in data['pairs'] if (p['a'], p['status']) == (row['id'], 'a_stronger') or (p['b'], p['status']) == (row['id'], 'b_stronger')}
                line, = (l for l in table.splitlines() if l.startswith(f'| {names[row["id"]]} |'))
                share, ends, places, claims = (cell.strip() for cell in line.split('|')[2:6])
                self.assertEqual((share, ends, places), (f'{100 * whole["value"]:.1f}%', f'{100 * whole["low"]:.1f}% to {100 * whole["high"]:.1f}%', f'{rank["best"]} to {rank["worst"]}'))
                self.assertEqual(set() if claims == 'None' else set(claims.split(', ')), clear)


if __name__ == '__main__':
    unittest.main()
