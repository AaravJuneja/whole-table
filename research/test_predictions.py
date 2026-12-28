from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from research import live
from research.predictions import Shelf, awaiting, export, name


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
        got = export(batches, [datetime(2026, 12, 27, tzinfo=timezone.utc), None], played, [match('2027-01-09', 'Man City')], datetime(2027, 1, 8, tzinfo=timezone.utc))
        self.assertEqual([(m['home'], m['away'], m.get('outcome')) for m in got['matches']],
                         [('Hull City', 'Leeds United', 2), ('Brentford', 'Leeds United', 0), ('Manchester City', 'Leeds United', None)])
        self.assertEqual((got['matches'][1]['date'], got['matches'][1]['time']), ('2027-01-05', '19:30'))
        self.assertEqual((got['counted'], got['missed']), (3, 1))

    def test_an_upcoming_match_follows_the_latest_list(self):
        batches, now = [dict(number=1, matches=[match('2027-01-05', 'Hull')])], datetime(2027, 1, 4, tzinfo=timezone.utc)
        def shown(*listed, signed=datetime(2027, 1, 1, tzinfo=timezone.utc)):
            return [(m['date'], m.get('time')) for m in export(batches, [signed], [], list(listed), now)['matches']]
        self.assertEqual(shown(match('2027-01-05', 'Hull')), [('2027-01-05', '15:00')])
        self.assertEqual(shown(match('2027-01-09', 'Hull', clock='19:30')), [('2027-01-09', '19:30')])
        self.assertEqual(shown(match('2027-01-06', 'Hull', clock='00:00')), [('2027-01-06', None)])
        self.assertEqual(shown(match('2027-01-02', 'Hull')), [])  # brought forward and already played
        self.assertEqual(shown(), [])  # taken off the list
        self.assertEqual(shown(match('2027-01-05', 'Hull'), signed=datetime(2027, 1, 5, 14, 55, tzinfo=timezone.utc)), [])

    def test_results_are_fetched_only_for_matches_that_should_have_finished(self):
        batches = [dict(matches=[match('2027-01-05', 'Hull'), match('2027-01-05', 'Bury', 'E3'), match('2027-01-09', 'Leeds', 'D1'), match('2026-12-01', 'Ayr', 'SC0')])]
        played = [[['2027-01-05', 'E0', 'ENG:Hull', 'ENG:Leeds'], 1, None, '2027-01-05T15:00Z']]
        self.assertEqual(awaiting(batches, played, datetime(2027, 1, 6, tzinfo=timezone.utc)), [(2026, 'E3')])

    def test_an_unchanged_file_is_not_downloaded_again(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(live, 'STORE', Path(folder)), \
                mock.patch.object(live, 'download', side_effect=[(b'x', 'tag', ''), (None, 'tag', '')]) as download:
            first = Shelf(Path(folder) / 'site.json').fresh('a.csv')
            self.assertEqual(Shelf(Path(folder) / 'site.json').fresh('a.csv'), first)
            self.assertEqual(download.call_args.args, ('a.csv', 'tag'))

    def test_a_new_club_name_stays_within_the_fonts(self):
        self.assertEqual((name('GER:Årby Süd'), name('GER:FC Koln')), ('Arby Sud', 'FC Köln'))


if __name__ == '__main__':
    unittest.main()
