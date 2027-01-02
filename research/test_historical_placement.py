# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from model.inputs import Fixture
from model.strength import Network
from . import historical_placement
from .historical_placement import audit, load, placing, read_result, save


def fixture(year, home, away, number, competition, *, phase='main'):
    return Fixture(year, date(year, 8, 1), competition, '', f'{home}:{number}', f'{away}:{number}', home, away, 'nominal', phase)


class HistoricalSchedule(TestCase):
    def test_attendance_and_actual_home_side_survive_narrowing(self):
        matches = [[year, f'{year}-08-01', division, '', f'{division}:0', f'{division}:1', division, division, 'nominal', 'main', 0, None]
                   for year in range(2015, 2020) for division in placing.OURS]
        for day, venue, closed_minutes, home_sign in (
            ('2020-06-01', 'nominal', 90, 1), ('2020-06-02', 'nominal', 45, 1),
            ('2020-06-03', 'neutral', 90, 1), ('2020-06-04', 'alternate host', 90, -1),
            ('2020-06-05', 'nominal', 0, 1),
        ):
            shot = None if home_sign == -1 else 0.0
            matches.append([2019, day, 'X', '', 'X:0', 'X:1', 'X', 'X', venue, 'main', closed_minutes, home_sign, 0, shot])
        data = dict(matches=matches, tiers={}, settings=[], cover=[], centers={})
        rows, *_ = load(json.dumps(data), year=2019)
        fixtures = tuple(placing.own(f, placing.OURS) for f, _, _ in rows[-5:])
        self.assertEqual([f.home_division for f in fixtures], [''] * 5)
        network = Network(fixtures, {(2019, 'X:0'): 'X', (2019, 'X:1'): 'X'}, 2019)
        self.assertEqual(network.design[:, network.index['home', 'X']].toarray().ravel().tolist(), [1, 1, 0, -1, 1])
        self.assertEqual(network.design[:, network.index['closed_doors',]].toarray().ravel().tolist(), [1, 0.5, 0, -1, 0])
        matches[-2][-1] = 0.0
        with self.assertRaisesRegex(ValueError, 'shot model does not support a reversed home designation'):
            load(json.dumps(data), year=2019)
        matches[-2][-1] = None
        matches[-1][-4] = 30
        with self.assertRaisesRegex(ValueError, 'Invalid closed-door minutes'):
            load(json.dumps(data), year=2019)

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
        previous = audit([(f, 0, None) for f in fixtures if f.season <= 2022], year=2022)
        self.assertEqual(previous['cross_tier_cups'][2022], {'E1': 1, 'SP2': 1})
        self.assertEqual(list(previous['cross_tier_cups']), list(range(2018, 2023)))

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
        earlier = [[2018, '2018-08-01', *row[2:]] for row in matches if row[0] == 2023]
        window = dict(data, matches=[*earlier, *[row for row in matches if row[0] < 2023], summer])
        load(json.dumps(window), year=2022)
        with self.assertRaisesRegex(ValueError, 'ending in 2023/24'):
            load(json.dumps(window))
        summer[0] = 2021
        with self.assertRaisesRegex(ValueError, 'Unexpected fixture date'):
            load(json.dumps(data))

    def test_copied_world_cannot_fill_another_slot(self):
        with TemporaryDirectory() as folder:
            first = Path(folder) / 'world-0.json'
            copy = Path(folder) / 'world-1.json'
            made = dict(seed=1, world=0)
            save(first, made, lambda: {'value': 1})
            copy.write_bytes(first.read_bytes())
            self.assertEqual(read_result(first, made), {'value': 1})
            with self.assertRaisesRegex(ValueError, 'Result belongs to another plan'):
                read_result(copy, made | {'world': 1})

    def test_non_finite_real_result_is_saved_and_cannot_be_rerun(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'real.json'
            made = dict(seed=1)
            save(path, made, lambda: {'result': [float('nan')]})
            self.assertEqual(read_result(path, made), {'error': 'Non-finite placement result', 'checks_passed': False})
            with self.assertRaisesRegex(ValueError, 'has already run'):
                save(path, made, lambda: {'result': [0.]})

    def test_lost_world_cannot_be_recreated_after_judgment(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'matches.json').write_text('{}')
            with (patch.object(historical_placement, 'load', return_value=(None,) * 5),
                  patch.object(historical_placement, 'audit', return_value={'passed': True}),
                  patch.object(historical_placement, 'commit', return_value='runner'),
                  patch.object(historical_placement, 'versions', return_value={}),
                  patch.object(historical_placement, 'published'),
                  patch.object(historical_placement, 'token', return_value='test-plan'),
                  patch.object(placing, 'attempt', return_value={'world_result': True}) as attempt,
                  patch('builtins.print'), patch('sys.argv', ['placement', 'plan', folder])):
                historical_placement.main()
                result_dir = root / 'test-plan'
                with patch('sys.argv', ['placement', 'try', folder, '4']):
                    historical_placement.main()
                    world = result_dir / 'world-4.json'
                    world.unlink()
                    judgment = result_dir / 'invented.json'
                    judgment.write_text('{}')
                    with self.assertRaisesRegex(ValueError, 'already been judged'):
                        historical_placement.main()
                    judgment.unlink()
                    (result_dir / 'real.json').write_text('{}')
                    with self.assertRaisesRegex(ValueError, 'recover the missing invented judgment'):
                        historical_placement.main()
                with patch('sys.argv', ['placement', 'judge', folder]):
                    with self.assertRaisesRegex(ValueError, 'recover the missing invented judgment'):
                        historical_placement.main()
                self.assertFalse(world.exists())
                self.assertFalse(judgment.exists())
                attempt.assert_called_once()

    def test_expansion_binds_the_pool_and_requires_the_published_plan(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'matches.json').write_text('{}')
            options = ['--year', '2025', '--seed', '7', '--expansion']
            ours = historical_placement.EXPANSION
            with (patch.object(historical_placement, 'load', return_value=(None,) * 5) as load_rows,
                  patch.object(historical_placement, 'audit', return_value={'passed': True}),
                  patch.object(historical_placement, 'commit', return_value='runner'),
                  patch.object(historical_placement, 'versions', return_value={}),
                  patch.object(historical_placement, 'published', side_effect=ValueError('Unpublished')) as published,
                  patch.object(placing, 'attempt', return_value={'world_result': True}) as attempt,
                  patch('builtins.print')):
                with patch('sys.argv', ['placement', 'plan', folder, *options]):
                    historical_placement.main()
                    load_rows.assert_called_once_with(b'{}', 2025, ours=ours)
                plan_path, = root.glob('*/plan.json')
                made = json.loads(plan_path.read_bytes())
                self.assertEqual(made['divisions'], [*placing.OURS, 'B1', 'T1'])
                key = plan_path.parent.name
                with patch('sys.argv', ['placement', 'try', folder, '4', *options, '--plan', key]):
                    with self.assertRaisesRegex(ValueError, 'Unpublished'):
                        historical_placement.main()
                    published.assert_called_once_with(key)
                    attempt.assert_not_called()
                    published.side_effect = None
                    historical_placement.main()
                attempt.assert_called_once_with(None, None, None, None, None, 7, 2025, 4, ours=ours)
                self.assertEqual(read_result(plan_path.parent / 'world-4.json', made | {'world': 4}), {'world_result': True})

    def test_sealed_placements_require_both_cup_pools_in_all_five_seasons(self):
        for year, ours in ((2016, placing.OURS), (2017, placing.OURS), (2018, placing.OURS),
                           (2025, historical_placement.EXPANSION)):
            with self.subTest(year=year):
                self.check_cup_pools(year, ours)

    def check_cup_pools(self, year, ours):
        top = [d for d in ours if d not in placing.PAIRS]
        rows = [(fixture(year, home, away, club, 'Champions League'), 0, None)
                for home, away in zip(top, top[1:]) for club in range(3)]
        rows += [(fixture(season, low, high, club, cup), 0, None) for season in range(year - 4, year + 1)
                 for (low, high), cup in zip(placing.PAIRS.items(), ('FA Cup', 'Copa del Rey')) for club in range(2)]
        rows += [(fixture(year - 2, low, high, 2, cup), 0, None)
                 for (low, high), cup in zip(placing.PAIRS.items(), ('FA Cup', 'Copa del Rey'))]
        rows += [(fixture(year - 1, home, away, 0, 'Champions League'), 0, None) for home, away in zip(top, top[1:])]
        self.assertTrue(audit(rows, year=year, ours=ours)['passed'])
        for cup in ('FA Cup', 'Copa del Rey'):
            missing_pool = [r for r in rows if not (r[0].season == year - 4 and r[0].competition == cup)]
            report = audit(missing_pool, year=year, ours=ours)
            self.assertTrue(report['connected'])
            self.assertFalse(report['passed'])

    def test_interrupted_expansion_real_fit_cannot_start_again(self):
        def interrupted():
            raise KeyboardInterrupt

        with TemporaryDirectory() as folder:
            path = Path(folder) / 'real.json'
            made = {'seed': 7}
            with self.assertRaises(KeyboardInterrupt):
                save(path, made, interrupted, seal_at_start=True)
            self.assertFalse(path.exists())
            self.assertEqual(json.loads(path.with_suffix('.started.json').read_bytes()), made)
            with self.assertRaisesRegex(ValueError, 'already started'):
                save(path, made, lambda: self.fail('A second fit started'), seal_at_start=True)

    def test_sealed_placements_cannot_recreate_results_after_judgment_starts(self):
        for year, flags in (('2016', []), ('2017', []), ('2018', []), ('2025', ['--expansion'])):
            with self.subTest(year=year):
                self.check_sealed_placement(year, flags)

    def check_sealed_placement(self, year, flags):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'matches.json').write_text('{}')
            options = ['--year', year, '--seed', '7', *flags]
            with (patch.object(historical_placement, 'load', return_value=(None,) * 5),
                  patch.object(historical_placement, 'audit', return_value={'passed': True}),
                  patch.object(historical_placement, 'commit', return_value='runner'),
                  patch.object(historical_placement, 'versions', return_value={}),
                  patch.object(historical_placement, 'published'),
                  patch.object(placing, 'TRIES', 1),
                  patch.object(placing, 'attempt', return_value={}) as attempt,
                  patch.object(placing, 'tried', return_value={'passed': True}) as tried,
                  patch.object(placing, 'run', side_effect=KeyboardInterrupt) as fit,
                  patch('builtins.print')):
                def command(step, *args):
                    with patch('sys.argv', ['placement', step, folder, *args, *options]):
                        historical_placement.main()

                command('plan')
                plan, = root.glob('*/plan.json')
                with patch('sys.stderr'), self.assertRaises(SystemExit):
                    command('try', '0')
                options.extend(['--plan', plan.parent.name])
                command('try', '0')
                command('judge')
                judgment = plan.with_name('invented.json')
                saved = judgment.read_bytes()
                judgment.unlink()
                with self.assertRaisesRegex(ValueError, 'The judgment already started'):
                    command('judge')
                judgment.write_bytes(saved)
                with self.assertRaises(KeyboardInterrupt):
                    command('run')
                judgment.unlink()
                plan.with_name('world-0.json').unlink()
                for step, args in [('try', ('0',)), ('judge', ())]:
                    with self.assertRaisesRegex(ValueError, 'The real fit already started'):
                        command(step, *args)
                attempt.assert_called_once()
                tried.assert_called_once()
                fit.assert_called_once()
