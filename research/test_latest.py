# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from research import latest
from research.test_scores import CLUBS, GIL_PORTO, NOW, PORTO_GIL, box, page


TIMES = {PORTO_GIL: NOW - timedelta(days=1)}
DIVISION = {'POR:porto': 'Primeira Liga', 'POR:gil': 'Primeira Liga', 'ENG:a': 'Premier League', 'ENG:b': 'Championship'}


def row(competition='Primeira Liga', pair=PORTO_GIL, day='2026-12-20', score=(2, 1), stage=''):
    result = 'home win' if score[0] > score[1] else 'draw' if score[0] == score[1] else 'away win'
    return dict(zip(latest.FIELDS, ('2026', day, competition, stage, *pair, *(DIVISION.get(club, '') for club in pair),
                                    'nominal', 'main', result, *map(str, score)), strict=True))


class Leagues(unittest.TestCase):
    def read(self, text, seen, now=NOW, matches=None, other=None):
        return latest.read_league(text, CLUBS, matches or {}, TIMES, other or {}, seen, now)

    def test_a_score_counts_after_six_hours_and_a_change_starts_again(self):
        seen, later = {}, NOW + timedelta(hours=6)
        self.assertEqual(self.read(page('|match_FCP_GVF=2–1'), seen)[:2], ({}, ['POR:porto v POR:gil: too new']))
        self.assertEqual(self.read(page('|match_FCP_GVF=2–2'), seen, later)[0], {})
        self.assertEqual(self.read(page('|match_FCP_GVF=2–2'), seen, later + timedelta(hours=6))[0], {PORTO_GIL: ('2026-12-28', (2, 2), 'nominal', '')})

    def test_a_second_source_counts_at_once(self):
        self.assertIn(PORTO_GIL, self.read(page('|match_FCP_GVF=2–1'), {}, other={PORTO_GIL: (2, 1)})[0])

    def test_a_confirmed_match_is_not_new_and_a_difference_is_noted(self):
        new, notes, _ = self.read(page('|match_FCP_GVF=2–1'), {}, matches={PORTO_GIL: ('2026-12-28', (3, 1))})
        self.assertEqual(new, {})
        self.assertIn('Football-Data.co.uk has (3, 1), Wikipedia (2, 1)', notes[0])

    def test_points_deductions(self):
        for minus in '-−':
            self.assertEqual(self.read(page(table=f'|adjust_points_POR = {minus}4\n'), {})[2], {'POR:porto': -4})


class Cups(unittest.TestCase):
    PAIR = 'ENG:a', 'ENG:b'

    def read(self, kind, name, text, division, known=None, other=None, seen=None):
        return latest.read_cup(kind, name, text, CLUBS | {'A': 'ENG:a', 'B': 'ENG:b'}, division, known or {}, other or {}, {} if seen is None else seen, NOW)

    def cup(self, heading):
        return f'== {heading} ==\n' + box(home='[[A]]').replace('[[Ajax F.C.]]', '[[B]]')

    def test_a_uefa_match_with_a_known_ground(self):
        pair = 'POR:porto', 'NED:ajax'
        text = '===Matchday 6===\n' + box()
        new, _, look = self.read('uefa', 'Champions League', text, {}, other={pair: (2, 1)})
        self.assertEqual((new, look), ({}, {pair: 'new ground'}))
        new, _, look = self.read('uefa', 'Champions League', text, {}, {pair: 'nominal'}, {pair: (2, 1)})
        self.assertEqual((new, look), ({pair: ('2026-12-28', (2, 1), 'nominal', 'Matchday 6')}, {}))

    def test_only_cup_matches_between_our_divisions_count(self):
        seen = {'ENG:a ENG:b': [[2, 1], (NOW - timedelta(hours=7)).isoformat()]}
        self.assertEqual(list(self.read('cup', 'EFL Cup', self.cup('Quarter-finals'), DIVISION, seen=seen)[0]), [self.PAIR])
        self.assertEqual(self.read('cup', 'EFL Cup', self.cup('Quarter-finals'), DIVISION | {'ENG:b': 'Premier League'}, seen=seen), ({}, {}, {}))

    def test_fa_cup_semi_finals_are_on_neutral_ground(self):
        self.assertEqual(self.read('cup', 'FA Cup', self.cup('Semi-finals'), DIVISION)[2], {self.PAIR: 'neutral ground'})


class List(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        patch = mock.patch.object(latest, 'HOME', self.home)
        patch.start()
        self.addCleanup(patch.stop)
        (self.home / 'rosters.csv').write_text('the clubs\n')
        self.base = {'folder': self.home, 'fixtures': [], 'scores': [row()], 'byHand': [],
                     'rosters': [{'season': '2026', 'club': club, 'division': division} for club, division in DIVISION.items()]}
        self.confirmed = {'Primeira Liga': {PORTO_GIL: ('2026-12-20', (2, 1))}}
        self.state = {'files': {}, 'accepted': {name: {} for name in latest.scores.PAGES}, 'deductions': {}, 'list': None}

    def build(self):
        return latest.assemble(self.base, self.state, self.confirmed)

    def test_nothing_new(self):
        rows, corrections = self.build()
        self.assertEqual((rows, corrections), (self.base['scores'], []))
        self.assertIsNone(latest.save_list(self.base, rows, self.state, corrections))

    def test_new_matches_and_a_correction(self):
        self.confirmed['Primeira Liga'][PORTO_GIL] = '2026-12-20', (2, 2)
        self.state['accepted'] |= {'Primeira Liga': {' '.join(GIL_PORTO): ['2026-12-27', [0, 0], 'nominal', '']},
                                   'EFL Cup': {'ENG:a ENG:b': ['2026-12-28', [1, 3], 'nominal', 'Quarter-finals']}}
        rows, corrections = self.build()
        self.assertEqual(rows, [row(score=(2, 2)), row(pair=GIL_PORTO, day='2026-12-27', score=(0, 0)),
                                row('EFL Cup', ('ENG:a', 'ENG:b'), '2026-12-28', (1, 3), 'Quarter-finals')])
        self.assertEqual(corrections, [{'before': row(), 'after': row(score=(2, 2))}])

    def test_a_confirmed_match_that_disappears_stops_everything(self):
        self.confirmed['Primeira Liga'] = {}
        with self.assertRaisesRegex(ValueError, 'no longer has'):
            self.build()

    def test_impossible_matches_stop_everything(self):
        for name, match in (('Primeira Liga', {'POR:gil ENG:a': ['2026-12-27', [0, 0], 'nominal', '']}),
                            ('Primeira Liga', {' '.join(GIL_PORTO): ['2026-12-20', [0, 0], 'nominal', '']}),
                            ('EFL Cup', {'ENG:a ENG:b': [str(date.today() + timedelta(days=2)), [0, 0], 'nominal', '']})):
            self.state['accepted'] = {name: match}
            with self.subTest(match), self.assertRaisesRegex(ValueError, 'Impossible'):
                self.build()


class Publishing(unittest.TestCase):
    def rank(self, move, last='old', **options):
        exported = {'cutoff': '2026-12-29', 'divisions': [{'name': 'One', 'whole': {'value': .5 + move}}], 'counted': {}, 'model': {}}
        published = {'cutoff': '2026-12-22', 'divisions': [{'name': 'One', 'whole': {'value': .5}}], 'model': {'inputManifest': last}}
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / 'lists' / 'new').mkdir(parents=True)
            (home / 'lists' / 'new' / 'manifest.json').write_text('{"matches": 2, "added": 1, "unconfirmed": 1}')
            (home / 'season-2026.json').write_text(latest.json.dumps(published))
            (home / 'fits' / 'older').mkdir(parents=True)
            with (mock.patch.object(latest, 'HOME', home), mock.patch.object(latest.inputs, 'ROOT', home), mock.patch.object(latest.season, 'run') as run,
                  mock.patch.object(latest.season, 'export', return_value=exported) as export):
                run.side_effect = lambda season, output, given, only_ranking: output.mkdir()
                try:
                    return latest.rank('new', **{'every_check': False} | options), run, export, latest.read_json(home / 'season-2026.json')
                finally:
                    self.left = sorted(path.name for path in home.glob('*.json')), len(list((home / 'fits').iterdir()))

    def test_an_update_keeps_the_last_checks(self):
        _, run, export, found = self.rank(.01)
        self.assertTrue(run.call_args.kwargs['only_ranking'])
        self.assertEqual(export.call_args.kwargs['checked'], latest.read_json(latest.PUBLISHED))
        self.assertEqual((found['cutoff'], found['counted']), ('2026-12-29', {'unconfirmed': 1}))
        self.assertEqual(self.left, (['season-2026.json'], 2))

    def test_a_complete_run_replaces_them_and_clears_old_fits(self):
        _, run, export, _ = self.rank(.01, every_check=True)
        self.assertEqual((run.call_args.kwargs['only_ranking'], export.call_args.kwargs['checked']), (False, None))
        self.assertEqual(self.left, (['checked.json', 'season-2026.json'], 1))

    def test_a_big_move_waits_for_a_person(self):
        with self.assertRaisesRegex(ValueError, "moved too far.*'One': -4.0"):
            self.rank(-.04)
        self.assertEqual(self.rank(-.04, approved=True)[3]['cutoff'], '2026-12-29')

    def test_the_same_match_list_is_not_fitted_twice(self):
        manifest = latest.sha256(b'{"matches": 2, "added": 1, "unconfirmed": 1}').hexdigest()
        said, run, *_ = self.rank(.01, last=manifest)
        self.assertEqual((said, run.called), ('Nothing new', False))


if __name__ == '__main__':
    unittest.main()
