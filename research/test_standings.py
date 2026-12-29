# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

import unittest

from research import standings


class Order(unittest.TestCase):
    def order(self, division, scores, **deductions):
        return ''.join(row['club'] for row in standings.table(division, scores, deductions))

    def test_a_row(self):
        rows = standings.table('Serie A', {('a', 'b'): (2, 1), ('b', 'a'): (0, 0)}, {'a': -1})
        self.assertEqual(rows[0], dict(position=1, club='a', played=2, won=1, drawn=1, lost=0, goalsFor=2, goalsAgainst=1, adjustment=-1, points=3))

    def test_a_deduction_moves_a_club_down(self):
        scores = {('a', 'b'): (1, 0)}
        self.assertEqual((self.order('Championship', scores), self.order('Championship', scores, a=-4)), ('ab', 'ba'))

    def test_head_to_head_waits_for_both_matches(self):
        # a and b have six points each. b has the better difference and a won their match.
        scores = {('a', 'b'): (1, 0), ('a', 'c'): (1, 0), ('b', 'c'): (5, 0), ('b', 'd'): (5, 0)}
        for division, first in (('La Liga', 'b'), ('Serie A', 'b'), ('Primeira Liga', 'a')):
            self.assertEqual(self.order(division, scores)[0], first, division)
        both = scores | {('b', 'a'): (0, 0)}
        for division, first in (('La Liga', 'a'), ('Segunda', 'a'), ('Ligue 1', 'b'), ('Premier League', 'b')):
            self.assertEqual(self.order(division, both)[0], first, division)

    def test_ligue_1_puts_head_to_head_before_goals_scored(self):
        # a and b are level on points and difference, and b scored more.
        scores = {('a', 'b'): (1, 0), ('b', 'a'): (0, 0), ('a', 'c'): (0, 1), ('b', 'c'): (4, 3)}
        self.assertEqual(self.order('Ligue 1', scores)[:2], 'ab')
        self.assertEqual(self.order('Bundesliga', scores)[:2], 'ba')

    def test_the_eredivisie_favours_fewer_matches(self):
        scores = {('a', 'c'): (9, 0), ('a', 'd'): (0, 1), ('b', 'd'): (1, 0)}
        self.assertEqual(self.order('Eredivisie', scores)[0], 'b')

    def test_level_clubs_are_alphabetical(self):
        self.assertEqual(self.order('Serie A', {('b', 'a'): (1, 1)}), 'ab')


if __name__ == '__main__':
    unittest.main()
