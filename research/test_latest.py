# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

from datetime import date, datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from model.inputs import Fixture
from research import latest, ranking
from research.test_scores import CLUBS, GIL_PORTO, NOW, PORTO_GIL, box, page


TIMES = {PORTO_GIL: NOW - timedelta(days=1)}
DIVISION = {'POR:porto': 'Primeira Liga', 'POR:gil': 'Primeira Liga', 'ENG:a': 'Premier League', 'ENG:b': 'Championship'}


def row(competition='Primeira Liga', pair=PORTO_GIL, day='2026-12-20', score=(2, 1), stage=''):
    result = 'home win' if score[0] > score[1] else 'draw' if score[0] == score[1] else 'away win'
    return dict(zip(latest.FIELDS, ('2026', day, competition, stage, *pair, *(DIVISION.get(club, '') for club in pair),
                                    'nominal', 'main', result, *map(str, score)), strict=True))


class Leagues(unittest.TestCase):
    def read(self, text, seen, now=NOW, matches=None, other=None, kept=()):
        return latest.read_league(text, CLUBS, matches or {}, kept, TIMES, other or {}, seen, now)

    def test_a_score_counts_after_six_hours_and_a_change_starts_again(self):
        seen, later = {}, NOW + timedelta(hours=6)
        self.assertEqual(self.read(page('|match_FCP_GVF=2–1'), seen)[:2], ({}, ['POR:porto v POR:gil: too new']))
        self.assertEqual(self.read(page('|match_FCP_GVF=2–2'), seen, later)[0], {})
        self.assertEqual(self.read(page('|match_FCP_GVF=2–2'), seen, later + timedelta(hours=6))[0], {PORTO_GIL: ('2026-12-28', (2, 2), 'nominal', '')})

    def test_a_score_that_leaves_and_returns_starts_again(self):
        seen = {}
        for hours, text in ((0, '2–1'), (1, ''), (7, '2–1')):
            found = self.read(page(f'|match_FCP_GVF={text}'), seen, NOW + timedelta(hours=hours))[0]
        self.assertEqual(found, {})
        self.assertIn(PORTO_GIL, self.read(page('|match_FCP_GVF=2–1'), seen, NOW + timedelta(hours=13))[0])

    def test_a_page_that_lost_many_scores_is_refused(self):
        known = {(f'POR:{i}', 'POR:porto'): ('2026-12-01', (0, 0)) for i in range(6)}
        with self.assertRaisesRegex(ValueError, '6 known scores are missing'):
            self.read(page('|match_FCP_GVF=2–1'), {}, matches=known)
        with self.assertRaisesRegex(ValueError, '6 known scores are missing'):
            self.read(page('|match_FCP_GVF=2–1'), {}, kept=[' '.join(pair) for pair in known])

    def test_a_match_off_the_fixture_list_is_noted(self):
        self.assertEqual(self.read(page('|match_GVF_FCP=2–1'), {})[1], ['POR:gil v POR:porto: not on a fixture list'])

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

    def read(self, kind, name, text, division, venues=None, other=None, seen=None, grounds=None):
        read, accepted, waiting, look = latest.read_cup(kind, name, text, CLUBS | {'A': 'ENG:a', 'B': 'ENG:b'}, division, {} if grounds is None else grounds,
                                                        venues or {}, (), other or {}, {} if seen is None else seen, NOW)
        return {pair: read[pair] for pair in accepted}, waiting, look

    def cup(self, heading):
        return f'== {heading} ==\n' + box(home='[[A]]').replace('[[Ajax F.C.]]', '[[B]]')

    def test_a_uefa_match_with_a_known_ground(self):
        pair = 'POR:porto', 'NED:ajax'
        text = '===Matchday 6===\n' + box()
        new, _, look = self.read('uefa', 'Champions League', text, {}, other={pair: (2, 1)})
        self.assertEqual((new, look), ({}, {pair: 'new ground'}))
        new, _, look = self.read('uefa', 'Champions League', text, {}, {pair: 'nominal'}, {pair: (2, 1)})
        self.assertEqual((new, look), ({pair: ('2026-12-28', (2, 1), 'nominal', 'Matchday 6')}, {}))

    def test_a_ground_from_the_league_phase_is_known_in_the_knockouts(self):
        pair, grounds = ('POR:porto', 'NED:ajax'), {}
        self.read('uefa', 'Champions League', box(), {}, {pair: 'nominal'}, grounds=grounds)
        new, waiting, look = self.read('uefa', 'Champions League', '== Round of 16 ==\n' + box(), {}, grounds=grounds)
        self.assertEqual((new, waiting, look), ({}, {pair: 'too new'}, {}))

    def test_matches_typed_by_hand_are_not_lost_from_the_page(self):
        clubs = {f'{side}{i}': f'ENG:{side}{i}' for side in 'ab' for i in range(6)}
        division = {club: 'Premier League' if ':a' in club else 'Championship' for club in clubs.values()}
        text = '== Third round ==\n' + ''.join(box('1–1', f'[[a{i}]]', more='|aet=yes\n').replace('[[Ajax F.C.]]', f'[[b{i}]]') for i in range(6))
        typed = {(f'ENG:a{i}', f'ENG:b{i}'): 'nominal' for i in range(6)}
        self.assertEqual(latest.read_cup('cup', 'FA Cup', text, clubs, division, {}, typed, (), {}, {}, NOW)[3], dict.fromkeys(typed, 'extra time'))
        with self.assertRaisesRegex(ValueError, '6 known scores are missing'):
            latest.read_cup('cup', 'FA Cup', '', clubs, division, {}, typed, (), {}, {}, NOW)

    def test_a_refused_page_teaches_no_grounds(self):
        pair, grounds = ('POR:porto', 'NED:ajax'), {}
        with self.assertRaises(ValueError):
            latest.read_cup('uefa', 'Champions League', box(), CLUBS, {}, grounds, {pair: 'nominal'}, [f'A:{i} B:{i}' for i in range(6)], {}, {}, NOW)
        self.assertEqual(grounds, {})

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
        self.base = {'folder': self.home, 'fixtures': [], 'scores': [row()], 'byHand': [], 'typed': False, 'deductions': {name: {} for name in latest.scores.PAGES},
                     'rosters': [{'season': '2026', 'club': club, 'division': division} for club, division in DIVISION.items()]}
        self.confirmed = {'Primeira Liga': {PORTO_GIL: ('2026-12-20', (2, 1))}}
        self.state = {'files': {}, 'accepted': {name: {} for name in latest.scores.PAGES}, 'confirmed': {}, 'list': None}

    def build(self):
        return latest.assemble(self.base, self.state, self.confirmed)

    def test_nothing_new(self):
        rows, corrections = self.build()
        self.assertEqual((rows, corrections), (self.base['scores'], []))
        self.assertIsNone(latest.save_list(self.base, rows, self.state, corrections))

    def test_a_typed_deduction_makes_a_new_list(self):
        self.base['typed'] = True
        rows, corrections = self.build()
        with mock.patch.object(latest, 'tables_of', return_value={}):  # the other leagues have no matches here
            self.state['list'] = latest.save_list(self.base, rows, self.state, corrections)
            self.assertTrue((self.home / 'lists' / self.state['list'] / 'manifest.json').exists())
            self.assertEqual(latest.save_list(self.base, rows, self.state, corrections), self.state['list'])

    def test_our_own_fixture_lists_replace_the_forecast_ones(self):
        head = b'Div,Date,Time,HomeTeam,AwayTeam\n'
        for name, text in {'old': b'P1,02/01/2027,18:00,Porto,Gil Vicente', 'moved': b'P1,03/01/2027,18:00,Porto,Gil Vicente', 'empty': b''}.items():
            (self.home / f'{name}.csv').write_bytes(head + text)
        batches = [{'made': f'2026-12-{day}T13:00Z', 'sources': {'fixtures': 'old'}} for day in (27, 28)]  # the second was saved late
        own = [['2026-12-28T12:00:00+00:00', 'moved']]
        for body, dates in ((None, [['2027-01-02'], ['2027-01-03']]), (head, [['2027-01-02'], ['2027-01-03'], []])):
            self.state['lists'] = 'tag', own
            with (mock.patch.object(latest.live, 'STORE', self.home), mock.patch.object(latest.live, 'load_batches', return_value=(batches, None)),
                  mock.patch.object(latest.live, 'download', return_value=(body, 'new', '')), mock.patch.object(latest.live, 'keep', return_value='empty')):
                found = latest.fixture_lists(self.state)
            self.assertEqual([[match['date'] for match in listed] for listed in found], dates)
        self.assertEqual((self.state['lists'][0], len(self.state['lists'][1])), ('new', 2))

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

    def test_so_does_one_that_was_confirmed_later(self):
        self.confirmed['Primeira Liga'][GIL_PORTO] = '2026-12-27', (0, 0)
        self.build()
        del self.confirmed['Primeira Liga'][GIL_PORTO]
        with self.assertRaisesRegex(ValueError, 'no longer has.*POR:gil'):
            self.build()

    def test_a_result_typed_by_hand_replaces_the_one_we_had(self):
        pair = 'POR:porto', 'NED:ajax'
        old, new = (row('Champions League', pair, day, score, 'League phase') for day, score in (('2026-12-08', (1, 0)), ('2026-12-09', (1, 1))))
        self.base['scores'].insert(0, old)
        typed = dict(page='Champions League, league phase', home=pair[0], away=pair[1], date='2026-12-09', score=[1, 1], venue='nominal', stage='Matchday 6')
        self.base['byHand'] = [typed]
        rows, corrections = self.build()
        self.assertEqual((rows, corrections), ([new, row()], [{'before': old, 'after': new}]))
        self.base['byHand'] = [typed | {'page': 'Champions League, knockout phase', 'date': '2026-12-15'}]  # they met again
        self.assertEqual(len(self.build()[0]), 3)

    def collect(self, text):
        """One run with nothing but the page of the EFL Cup."""
        page, patches = 'EFL Cup', dict(pages={} if text is None else {'EFL Cup': text}, confirmed={}, fixture_lists=[])
        with mock.patch.object(latest, 'PAGES', {page: latest.PAGES[page]}), mock.patch.object(latest.subprocess, 'run'):
            with mock.patch.multiple(latest, **{name: mock.Mock(return_value=value) for name, value in patches.items()}):
                look = latest.collect(self.state, self.base, NOW)[2]
        return self.state['accepted'][page], self.state['seen'][page], look

    def test_a_page_that_breaks_or_vanishes_keeps_what_it_gave(self):
        clubs = {'A': 'ENG:a', 'B': 'ENG:b'}
        text = '== Quarter-finals ==\n' + box(home='[[A]]').replace('[[Ajax F.C.]]', '[[B]]')
        since = [[2, 1], (NOW - timedelta(hours=7)).isoformat()]
        self.state['seen'] = {'EFL Cup': {'ENG:a ENG:b': since}}
        with mock.patch.object(latest.scores, 'names', return_value=clubs):
            accepted = self.collect(text)[0]
            self.assertEqual(list(accepted), ['ENG:a ENG:b'])
            self.assertEqual(self.collect(None), (accepted, {'ENG:a ENG:b': since}, ["EFL Cup: ValueError('The page is gone')"]))
            self.state['seen']['EFL Cup']['ENG:c ENG:d'] = since  # a score still waiting has to start again
            _, seen, look = self.collect(None)
            self.assertEqual((list(seen), len(look)), (['ENG:a ENG:b'], 1))
            self.assertEqual(self.collect(text)[0], accepted)
            self.state['accepted']['EFL Cup'] = {}
            self.assertEqual(self.collect(None)[1], {})

    def test_impossible_matches_stop_everything(self):
        for name, match in (('Primeira Liga', {'POR:gil ENG:a': ['2026-12-27', [0, 0], 'nominal', '']}),
                            ('Primeira Liga', {' '.join(GIL_PORTO): ['2026-12-20', [0, 0], 'nominal', '']}),
                            ('EFL Cup', {'ENG:a ENG:b': [str(date.today() + timedelta(days=2)), [0, 0], 'nominal', '']})):
            self.state['accepted'] = {name: match}
            with self.subTest(match), self.assertRaisesRegex(ValueError, 'Impossible'):
                self.build()


class Publishing(unittest.TestCase):
    ROWS = [(Fixture(2026, date(2026, 12, 29), 'E0', '', 'ENG:a', 'ENG:b', 'E0', 'E0', 'nominal', 'main'), 1, None),
            (Fixture(2026, date(2026, 12, 29), 'E0', '', 'ENG:a', 'ENG:c', 'E0', 'E0', 'nominal', 'main'), 0, .1)]
    NEW = ranking.fingerprint(ranking.match_keys(ROWS, 2026))

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        list_ = self.home / 'lists' / 'new'
        list_.mkdir(parents=True)
        for name in ('scores.csv', 'tables.json'):
            (list_ / name).write_text('{"one": ["a row"]}')
        outputs = {name: latest.inputs.digest(list_ / name) for name in ('scores.csv', 'tables.json')}
        (list_ / 'manifest.json').write_text(latest.json.dumps({'outputs': outputs}))
        (self.home / 'comparisons').mkdir()
        (self.home / 'comparisons' / 'older.json').write_text('{}')
        published = self.home / 'published.json'
        self.original = self.table(manifest=ranking.INPUT, unconfirmed=1)
        published.write_text(latest.json.dumps(self.original))
        self.enterContext(mock.patch.object(latest, 'PUBLISHED', published))

    def table(self, value=.5, manifest='old', cutoff='2026-12-22', failed=False, **counted):
        return {'cutoff': cutoff, 'divisions': [{'id': 'one', 'name': 'One', 'finalTable': ['a row'], 'whole': {'value': value}, 'unresolved': failed}], 'counted': counted, 'model': {'inputManifest': manifest}}

    def record(self, table, rows=ROWS):
        return {'ranking': table, 'matches': ranking.match_keys(rows, latest.YEAR)}

    def rank(self, last=None, checked=None, unconfirmed=1, rows=ROWS, original=(), failed=False, **options):
        for name, value in (('ranking-2026', self.table() if last is None else last), ('ranking-checked', checked)):
            if value:
                (self.home / f'{name}.json').write_text(latest.json.dumps(value))
        state = {'list': 'new', 'accepted': {name: {} for name in latest.scores.PAGES} | {'Serie A': dict.fromkeys(range(unconfirmed))}}
        document = lambda base, result, rows, *, manifest, **_: self.table(.51, manifest, '2026-12-29', failed)
        with (mock.patch.object(latest, 'HOME', self.home), mock.patch.object(latest, 'shots_of', return_value={}),
              mock.patch.object(latest.placing, 'read', return_value=(original, {}, None, None, None)),
              mock.patch.multiple(latest.ranking, replaced=mock.Mock(return_value=rows),
                                  compare=mock.DEFAULT, checks=mock.DEFAULT, document=mock.DEFAULT) as made):
            made['compare'].return_value = {'usual': 1}
            made['checks'].return_value = {'starting': 2}
            made['document'].side_effect = document
            said = latest.rank(state, **{'every_check': False} | options)
        return said, made, latest.read_json(self.home / 'ranking-2026.json')

    def left(self):
        return sorted(path.name for path in self.home.glob('ranking-*.json')), len(list((self.home / 'comparisons').iterdir()))

    def test_an_update_keeps_the_last_checks(self):
        _, made, found = self.rank()
        self.assertFalse(made['checks'].called)
        self.assertEqual(made['document'].call_args.kwargs['checked'], latest.read_json(latest.PUBLISHED))
        self.assertEqual((found['cutoff'], found['counted'], self.left()), ('2026-12-29', {'unconfirmed': 1}, (['ranking-2026.json'], 2)))

    def test_a_complete_run_reuses_the_comparison_and_clears_old_ones(self):
        self.rank()
        _, made, _ = self.rank(every_check=True)
        self.assertEqual((made['compare'].called, made['checks'].called, made['document'].call_args.kwargs['checked']), (False, True, None))
        self.assertEqual(made['document'].call_args.args[1].keys(), {'usual', 'computed', 'starting'})
        self.assertEqual(self.left(), (['ranking-2026.json', 'ranking-checked.json'], 1))

    def test_an_interrupted_complete_run_starts_again(self):
        self.assertTrue(self.rank(last=self.table(manifest=self.NEW), every_check=True)[1]['checks'].called)

    def test_a_failed_check_is_published_and_reported(self):
        with mock.patch('sys.stdout', new_callable=StringIO) as output:
            _, _, found = self.rank(every_check=True, failed=True)
        self.assertEqual(output.getvalue(), 'LOOK Ranking checks failed for One\n')
        self.assertTrue(found['divisions'][0]['unresolved'])

    def test_the_same_matches_are_not_fitted_twice(self):
        same = self.table(manifest=self.NEW, unconfirmed=1)
        said, made, _ = self.rank(last=same)
        self.assertEqual((said, made['compare'].called), ('Nothing new', False))
        self.assertEqual(self.rank(last=same, checked=self.record(same), every_check=True)[0], 'Nothing new')

    def test_going_back_to_the_published_matches_never_refits_them_even_in_a_different_order(self):
        checked = self.record(self.table(manifest='later', failed=True))
        _, made, found = self.rank(last=checked['ranking'], checked=checked, original=self.ROWS, rows=self.ROWS[::-1], every_check=True)
        self.assertFalse(made['compare'].called)
        self.assertFalse(made['checks'].called)
        self.assertEqual(found, self.original)

    def test_the_first_run_writes_the_published_ranking(self):
        _, made, found = self.rank(rows=[], last=False)
        self.assertEqual((made['compare'].called, found), (False, self.original))

    def test_a_corrected_table_is_published_without_a_fit(self):
        last = self.table(manifest=self.NEW, unconfirmed=1)
        last['divisions'][0]['finalTable'] = ['a wrong row']
        _, made, found = self.rank(last=last)
        self.assertEqual((made['compare'].called, found['divisions'][0]['finalTable']), (False, ['a row']))

    def test_a_list_that_was_checked_before_is_published_again(self):
        _, made, found = self.rank(checked=self.record(self.table(manifest=self.NEW)), every_check=True)
        self.assertEqual((made['compare'].called, made['checks'].called, found['model']['inputManifest']), (False, False, self.NEW))

    def test_withdrawn_or_changed_matches_cannot_carry_old_checks(self):
        checked = self.record(self.table(manifest=self.NEW, failed=True))
        for rows in (self.ROWS[:1], [self.ROWS[0], (self.ROWS[1][0], 1, .1)]):
            _, made, _ = self.rank(checked=checked, rows=rows)
            self.assertEqual(made['document'].call_args.kwargs['checked'], self.original)

    def test_checks_carry_forward_when_their_matches_still_agree(self):
        checked = self.record(self.table(manifest='earlier'), self.ROWS[:1])
        _, made, _ = self.rank(checked=checked)
        self.assertEqual(made['document'].call_args.kwargs['checked'], checked['ranking'])

    def test_new_shots_keep_failed_checks_but_correcting_shots_invalidates_them(self):
        warning = self.table(manifest='earlier', failed=True)
        new_shots = [(self.ROWS[0][0], 1, .2), self.ROWS[1]]
        _, made, _ = self.rank(checked=self.record(warning), rows=new_shots)
        self.assertEqual(made['document'].call_args.kwargs['checked'], warning)
        _, made, _ = self.rank(checked=self.record(warning, new_shots))
        self.assertEqual(made['document'].call_args.kwargs['checked'], self.original)

    def test_a_confirmed_score_changes_the_count_without_a_fit(self):
        _, made, found = self.rank(last=self.table(manifest=self.NEW, leagues=5, unconfirmed=1), unconfirmed=0)
        self.assertEqual((made['compare'].called, found['counted']), (False, {'leagues': 5}))
