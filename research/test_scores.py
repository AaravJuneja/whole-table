# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

from datetime import datetime, timedelta, timezone
import unittest

from research import scores


CLUBS = {'Ajax F.C.': 'NED:ajax', 'FC Porto': 'POR:porto', 'Gil Vicente F.C.': 'POR:gil'}
NOW = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)
PORTO_GIL, GIL_PORTO = ('POR:porto', 'POR:gil'), ('POR:gil', 'POR:porto')


def page(*matches, table=''):
    names = '|name_FCP={{nowrap|[[FC Porto|Porto]]}}\n|name_GVF=[[Gil_Vicente F.C.|Gil]]\n'
    return '{{#invoke:Sports table|main\n|name_POR=[[FC Porto]]\n' + table + '}}\n{{#invoke:sports results|main\n' + names + '\n'.join(matches) + '\n}}'


class Reading(unittest.TestCase):
    def read(self, *matches, **options):
        return scores.read_page(page(*matches, **options), CLUBS)

    def test_scores_in_every_form_the_pages_use(self):
        for cell in ('2–1', ' 2-1 ', '[https://example.com/2026-12-28/3-0 2–1]', '[[Some derby|2–1]]', '2&ndash;1<!-- was 1–1 -->', '2–1<ref>{{cite|9–9}}</ref>'):
            with self.subTest(cell):
                self.assertEqual(self.read(f'|match_FCP_GVF={cell}')[0], {PORTO_GIL: (2, 1)})

    def test_matches_without_a_score_are_left_out(self):
        self.assertEqual(self.read('|match_FCP_GVF=', '|match_GVF_FCP=[[Some derby|a]]')[0], {})

    def test_two_matches_can_share_a_line(self):
        self.assertEqual(self.read('|match_FCP_GVF=2–1 |match_GVF_FCP=0–0')[0], {PORTO_GIL: (2, 1), GIL_PORTO: (0, 0)})

    def test_the_table_may_use_other_codes(self):
        self.assertEqual(self.read(table='|win_POR=1 |draw_POR=0 |loss_POR=0 |gf_POR=2|ga_POR=1\n')[1],
                         {'POR:porto': dict(win=1, draw=0, loss=0, gf=2, ga=1)})

    def test_anything_unclear_stops_the_reading(self):
        for cells in (['|match_FCP_XXX=1–0'], ['|match_FCP_GVF=1–0 2–0'], ['|match_FCP_GVF=1–0', '|match_FCP_GVF=2–0'], ['|match_FCP_FCP=1–0']):
            with self.subTest(cells), self.assertRaises(ValueError):
                self.read(*cells)

    def test_flagged_and_unfinished_matches_are_not_a_second_source(self):
        match = dict(home={'name': 'P'}, away={'name': 'G'}, source_finished=True, score_90=[2, 1], score_issue=None)
        clubs = {'P': 'POR:porto', 'G': 'POR:gil'}
        self.assertEqual(scores.read_second([match], clubs), {PORTO_GIL: (2, 1)})
        for change in ({'source_finished': False}, {'score_90': None}, {'score_issue': 'conflict'}):
            self.assertEqual(scores.read_second([match | change], clubs), {})

    def test_every_club_has_one_name_in_each_source(self):
        for source, count in (('wikipedia', 238), ('footballData', 178), ('openLigaDB', 56), ('uefa', 108)):
            found = scores.names(source)
            self.assertEqual((len(found), len(set(found.values()))), (count, count))


class Support(unittest.TestCase):
    def split(self, table=None, second=None, since=None, found=None):
        return scores.supported(found or {PORTO_GIL: (2, 1)}, table or {}, second or {}, since or {}, NOW)

    def test_a_new_score_waits(self):
        self.assertEqual(self.split(), ({}, {PORTO_GIL: 'too new'}))

    def test_a_second_source_accepts_or_blocks(self):
        self.assertEqual(self.split(second={PORTO_GIL: (2, 1)})[0], {PORTO_GIL: 'OpenLigaDB'})
        old = {PORTO_GIL: NOW - timedelta(days=3)}
        self.assertEqual(self.split(second={PORTO_GIL: (1, 2)}, since=old)[1], {PORTO_GIL: 'OpenLigaDB has another score'})

    def test_both_clubs_rows_must_agree(self):
        porto, gil = dict(win=1, draw=0, loss=0, gf=2, ga=1), dict(win=0, draw=0, loss=1, gf=1, ga=2)
        self.assertEqual(self.split(table={'POR:porto': porto, 'POR:gil': gil})[0], {PORTO_GIL: 'league table'})
        for wrong in ({'POR:porto': porto}, {'POR:porto': porto, 'POR:gil': gil | {'ga': 3}}, {'POR:porto': porto, 'POR:gil': {'win': 0}}):
            self.assertEqual(self.split(table=wrong)[0], {})

    def test_a_match_entered_the_wrong_way_round_passes_the_table_but_not_the_kickoff_list(self):
        # Tenerife v Girona is like this on Wikipedia. A table can't tell home from away.
        table = {'POR:porto': dict(win=0, draw=1, loss=0, gf=1, ga=1), 'POR:gil': dict(win=0, draw=1, loss=0, gf=1, ga=1)}
        reversed_match = {GIL_PORTO: (1, 1)}
        self.assertEqual(self.split(table=table, found=reversed_match)[0], {GIL_PORTO: 'league table'})
        self.assertEqual(scores.reconcile({PORTO_GIL: (1, 1)}, reversed_match, {PORTO_GIL}), ({}, {}, {GIL_PORTO}))

    def test_time_in_place_counts_from_the_limit(self):
        self.assertEqual(self.split(since={PORTO_GIL: NOW - scores.UNCHANGED})[0], {PORTO_GIL: 'unchanged'})
        self.assertEqual(self.split(since={PORTO_GIL: NOW - scores.UNCHANGED + timedelta(seconds=1)})[0], {})

    def test_confirmed_scores_win_and_early_scores_are_left_out(self):
        fresh, differ, early = scores.reconcile({PORTO_GIL: (2, 1)}, {PORTO_GIL: (1, 2), GIL_PORTO: (0, 0)}, set())
        self.assertEqual((fresh, differ, early), ({}, {PORTO_GIL: ((2, 1), (1, 2))}, {GIL_PORTO}))
        self.assertEqual(scores.reconcile({}, {GIL_PORTO: (0, 0)}, {GIL_PORTO})[0], {GIL_PORTO: (0, 0)})


class Kickoffs(unittest.TestCase):
    NAMES = {'POR:Porto': 'POR:porto', 'POR:Gil Vicente': 'POR:gil'}

    def listed(self, *rows):
        return scores.live.fixtures(('Div,Date,Time,HomeTeam,AwayTeam\n' + '\n'.join(rows)).encode())

    def test_a_later_list_moves_a_match_and_forgets_none(self):
        lists = [self.listed('P1,29/12/2026,18:00,Porto,Gil Vicente'), self.listed('P1,30/12/2026,20:15,Porto,Gil Vicente'), self.listed()]
        self.assertEqual(scores.kickoffs(lists, self.NAMES), {PORTO_GIL: datetime(2026, 12, 30, 20, 15, tzinfo=timezone.utc)})

    def test_other_divisions_need_no_name(self):
        self.assertEqual(scores.kickoffs([self.listed('B1,29/12/2026,18:00,Genk,Gent')], self.NAMES), {})

    def test_a_match_is_over_two_hours_after_kickoff(self):
        for time, found in (('10:00', {PORTO_GIL}), ('10:01', set())):
            times = scores.kickoffs([self.listed(f'P1,29/12/2026,{time},Porto,Gil Vicente')], self.NAMES)
            self.assertEqual(scores.over(times, NOW), found)

    def test_a_match_without_a_time_waits_for_the_end_of_its_day(self):
        for day, found in (('28/12/2026', {PORTO_GIL}), ('29/12/2026', set())):
            times = scores.kickoffs([self.listed(f'P1,{day},,Porto,Gil Vicente')], self.NAMES)
            self.assertEqual(scores.over(times, NOW), found)



def box(score='2–1', home='[[FC Porto|Porto]]', stadium='[[Estádio do Dragão|Dragão]], [[Porto]]', more=''):
    return (f'{{{{#invoke:Football box|main\n|date       = {{{{Start date|2026|12|28|df=y}}}}\n|time = 21:00\n|team1      = {home} {{{{fbaicon|POR}}}}\n'
            f'|score      = {score}\n|team2      = {{{{fbaicon|NED}}}} [[Ajax F.C.]]\n|goals1     =\n*[[A|B]] {{{{goal|21}}}}\n|stadium    = {stadium}\n{more}}}}}\n')


class Boxes(unittest.TestCase):
    PAIR = 'POR:porto', 'NED:ajax'
    HOME = {('POR:porto', 'Estádio do Dragão'): 'nominal'}

    def ready(self, text, known=HOME, now=NOW):
        return scores.ready(scores.read_boxes(text, CLUBS), known, now)

    def test_a_finished_match(self):
        self.assertEqual(self.ready('===Matchday 1===\n' + box()), ({self.PAIR: ((2, 1), 'nominal')}, {}))

    def test_a_match_counts_from_the_end_of_its_day(self):
        for now, found in ((datetime(2026, 12, 28, 23, 59, tzinfo=timezone.utc), 0), (datetime(2026, 12, 29, tzinfo=timezone.utc), 1)):
            self.assertEqual(len(self.ready(box(), now=now)[0]), found)

    def test_a_match_without_a_score_is_left_out(self):
        for score in ('', '<!-- 2–1 -->', 'v'):
            self.assertEqual(self.ready(box(score)), ({}, {}))

    def test_a_person_looks_at_the_unusual_ones(self):
        for text, known, reason in ((box(more='|aet=yes\n'), self.HOME, 'extra time'), (box('2–1 (a.e.t.)'), self.HOME, 'extra time'),
                                    ('== Final ==\n' + box(), None, 'final'), (box(stadium='[[Wembley Stadium|Wembley]]'), self.HOME, 'new ground')):
            self.assertEqual(self.ready(text, known), ({}, {self.PAIR: reason}))

    def test_other_rounds_are_not_the_final(self):
        for heading in ('== Semi-finals ==', '=== Quarter-finals ==='):
            self.assertEqual(self.ready(f'{heading}\n' + box(), None), ({self.PAIR: ((2, 1), 'nominal')}, {}))

    def test_an_unknown_club_stops_uefa_and_is_skipped_in_a_cup(self):
        text = box(home='[[Leixões S.C.|Leixões]]') + box()
        with self.assertRaisesRegex(ValueError, 'Leixões'):
            scores.read_boxes(text, CLUBS)
        self.assertEqual(list(scores.read_boxes(text, CLUBS, outsiders=True)), [self.PAIR])

    def test_the_same_match_twice(self):
        self.assertEqual(len(scores.read_boxes(box() * 2, CLUBS)), 1)
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            scores.read_boxes(box() + box('2–2'), CLUBS)

    def test_grounds_come_from_checked_matches(self):
        boxes = scores.read_boxes(box(), CLUBS)
        self.assertEqual(scores.grounds(boxes, {self.PAIR: 'alternate host', ('NED:ajax', 'POR:porto'): 'nominal'}),
                         {('POR:porto', 'Estádio do Dragão'): 'alternate host'})


if __name__ == '__main__':
    unittest.main()
