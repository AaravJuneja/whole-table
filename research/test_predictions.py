from datetime import datetime, timezone
import unittest

from research import live
from research.predictions import export


def match(day, home, div='E0', clock='15:00'):
    return dict(division=div, home=f'ENG:{home}', away='ENG:Leeds', date=day, kickoff=f'{day}T{clock}Z', **{n: [.5, .3, .2] for n in live.NAMES})


class ExportTests(unittest.TestCase):
    def test_only_signed_forecasts_of_our_leagues_with_a_known_result_or_still_to_come(self):
        batches = [dict(number=1, matches=[match('2027-01-02', 'Hull'), match('2027-01-02', 'Fulham'), match('2027-01-02', 'Bury', 'E3'),
                                           match('2027-01-09', 'Man City'), match('2026-12-28', 'Everton'), match('2027-01-01', 'Brentford')]),
                   dict(number=2, matches=[match('2027-01-10', 'Arsenal')])]
        played = [[['2027-01-02', 'E0', 'ENG:Hull', 'ENG:Leeds'], -1, None, '2027-01-02T15:00Z'],
                  [['2027-01-03', 'E0', 'ENG:Chelsea', 'ENG:Leeds'], 0, None, '2027-01-03T15:00Z']]
        played.append([['2027-01-05', 'E0', 'ENG:Brentford', 'ENG:Leeds'], 1, None, '2027-01-05T19:30Z'])  # moved by four days
        got = export(batches, [datetime(2026, 12, 27, tzinfo=timezone.utc), None], played, datetime(2027, 1, 8, tzinfo=timezone.utc))
        self.assertEqual([(m['home'], m['away'], m.get('outcome')) for m in got['matches']],
                         [('Hull City', 'Leeds United', 2), ('Brentford', 'Leeds United', 0), ('Manchester City', 'Leeds United', None)])
        self.assertEqual((got['matches'][1]['date'], got['matches'][1]['time']), ('2027-01-05', '19:30'))
        self.assertEqual((got['counted'], got['missed']), (3, 1))


if __name__ == '__main__':
    unittest.main()
