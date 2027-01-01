# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Write the rankings the site shows from the newer model, and fit 2026/27 again after new matches.

  python -m research.ranking <season> <result.json> <old season file> <new season file>

This turns one season's saved result from `placing.py` into its season file. The old file gives the clubs, the league table and
anything else that doesn't come from the model. `latest.py` uses `compare` and `checks` for later matches of 2026/27: the same
comparison and seed, on a new input. The slower check against exact samples ran once, on matches up to 28 December 2026.
"""

import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from model import inputs
from model.inputs import CONTINENTAL, CROSS_TIER, Fixture
from model.placement import json_file, read_json, slug
from research import live, placing, scores


INPUT = 'e3bd6a43867bea101ffbf9b1a7b7f2703f606450c8f667ca72a470dcf9323640'
SEED = 2026122909
NAMES = {'E0': 'Premier League', 'E1': 'Championship', 'D1': 'Bundesliga', 'I1': 'Serie A', 'F1': 'Ligue 1', 'N1': 'Eredivisie',
         'P1': 'Primeira Liga', 'SP1': 'La Liga', 'SP2': 'Segunda'}
CODES = {name: code for code, name in NAMES.items()}
CUPS = CONTINENTAL | CROSS_TIER
START, SMALL, RATIO, CUP = 25, 15, 3.25, 2.24  # the limits in EXPERIMENTS.md


def known(club, names=scores.names('footballData')):
    """The site's key for a club. The wide match list keeps Football-Data.co.uk's name for some."""
    return names.get(club, club)


def replaced(rows, year, matches, shots):
    """The model's rows with one season's matches in our divisions, UEFA and the cups taken from a newer list.

    Other leagues stay as they are. `shots` holds each league match's log shot ratio by (division, home, away)."""
    last = [f for f, *_ in rows if f.season == year]
    clubs = {known(club): club for f in last for club in (f.home, f.away)} | {key: name for name, key in scores.names('wideList').items()}
    division = {club: div for f in last for club, div in ((f.home, f.home_division), (f.away, f.away_division))}
    found = []
    for row in matches:
        name, pair = CODES.get(row['competition'], row['competition']), [clubs[row[side]] for side in ('home', 'away')]
        goals = int(row['home_goals']) - int(row['away_goals'])
        found.append((Fixture(year, date.fromisoformat(row['date']), name, '', *pair, *(division[club] for club in pair), row['venue'], 'main'),
                      max(-3, min(3, goals)), shots.get((name, row['home'], row['away']))))
    old = [r for r in rows if r[0].season == year and r[0].competition not in NAMES.keys() | CUPS]
    return [r for r in rows if r[0].season < year] + sorted(old + found, key=lambda r: (r[0].day, r[0].competition, r[0].home, r[0].away))


def match_keys(rows, year):
    """Order-independent fingerprints of the model rows that the after-match update can change."""
    return sorted(sha256(json.dumps([f.day.isoformat(), f.competition, f.stage, f.home, f.away, f.home_division,
                                     f.away_division, f.venue, f.phase, margin, 0.0 if shot == 0 else shot],
                                    ensure_ascii=False).encode()).hexdigest()
                  for f, margin, shot in rows if f.season == year and f.competition in NAMES.keys() | CUPS)


def fingerprint(keys):
    return sha256(json.dumps([INPUT, keys]).encode()).hexdigest()


def ledger(rows):
    """Which matches connect our divisions, and what is left without each piece of evidence."""
    return placing.cut_ledger([placing.own(f, placing.OURS) for f, *_ in rows], placing.OURS)[0]


def streams(year):
    return [np.random.default_rng(s) for s in np.random.SeedSequence([SEED, year]).spawn(4)]


def compare(rows, tiers, cover, year):
    """The published comparison, as in `placing.run`."""
    found, settings, spreads = placing.comparison(rows, tiers, cover, streams(year)[0])
    return dict(settings=settings, spreads=spreads, usual=placing.summary(*placing.flat(found)), ledger=ledger(rows))


def checks(rows, tiers, year, result):
    """The checks on each division's place, as in `placing.run`."""
    x, spreads = np.array(result['settings']), {tuple(k.split('|')) if '|' in k else k: v for k, v in result['spreads'].items()}
    membership = placing.members(rows)
    build = lambda kept: placing.Shifted(kept, [], membership, year, tiers, spreads)
    full = placing.estimate(build(rows), placing.OURS, x)
    return dict(starting=placing.starting(build, rows, placing.OURS, x, full), removed=placing.removed(build, rows, placing.OURS, x, full)[1],
                second_tiers=placing.second_tiers(rows, placing.PAIRS, tiers, x, spreads, streams(year)[2]))


def check(id, name, summary, passed, *values):
    return {'id': id, 'name': name, 'status': 'pass' if passed else 'fail', 'summary': summary,
            'values': [dict(zip(('label', 'value', 'limit'), value)) for value in values]}


def links(result, code):
    left = result['ledger']['cuts'][f'cut:club:{slug(code)}']['direct_after_cut'][code]['matches']
    return check('direct-links', 'Direct links', 'We count the matches against the other divisions that are left without the clubs that played most of them.',
                 left > 0, ('Matches left', str(left), 'At least 1'))


def called(code, names=NAMES):
    name = names[code]
    return name if name in ('La Liga', 'Segunda', 'Serie A', 'Ligue 1') else f'the {name}'


def division_checks(result, code, labels, *, ours=placing.OURS, names=NAMES):
    """One division's checks in the form the site shows. `labels` names the clubs."""
    i = ours.index(code)
    shift = max(abs(v) for key, v in result['starting'].items() if key.split('|')[0] == code)
    moves, over = [], lambda m: min(m[0] / SMALL, m[1] / RATIO)  # above 1 is over the limit
    for key, (move, more) in result['removed'].items():
        cut = result['ledger']['cuts'][key]
        clubs, div = cut.get('tied_clubs', []), cut['label'].removesuffix(' most linked clubs')
        label = 'domestic cups' if key == 'all-cups' else f'the {div}' if not clubs else (
            ' and '.join(labels[known(club)] for club in clubs) if len(clubs) < 3 else f'the {len(clubs)} most-linked clubs in {called(div, names)}')
        moves.append((abs(move[i]), abs(move[i]) / max(more[i], 1e-9)**.5, move[i], label))
    size, ratio, move, label = closest = max(moves, key=over)
    expected = f'{ratio:.1f} times the expected size' if ratio < 100 else 'no expected size'
    found = [
        check('starting-strength', 'Starting strength', 'We move the league’s strength at the start of the first season by 200 Elo points, up and then down.',
              shift <= START, ('Largest shift in its final strength', f'{shift:.1f} Elo', f'{START} Elo')),
        links(result, code),
        check('link-removal', 'Link removal', 'We take out one piece of evidence at a time: each league’s most-linked clubs, each UEFA competition and all domestic cups.',
              over(closest) <= 1, (f'Shift closest to the limit, without {label}' if over(closest) <= 1 else f'Shift furthest over the limit, without {label}',
                           f'{"−" if move < 0 else "+"}{size:.1f} Elo, {expected}', f'{SMALL} Elo or {RATIO} times the expected size, whichever is larger')),
    ]
    if code in placing.PAIRS:
        tier = result['second_tiers'][code]
        z = tier['z']
        found.append(check('calibration-cup', 'Cup calibration', f'We forecast its cup matches against {called(placing.PAIRS[code])}, one week at a time, and compare the points it won.',
                           z is not None and abs(z) <= CUP, ('Matches', str(tier['matches'])),
                           ('Points won, with a draw as half', f'{tier["points"]:g}, against {tier["forecast"]:.1f} forecast'),
                           ('Distance from the forecast', 'No matches' if z is None else f'{abs(z):.2f} standard deviations', f'{CUP} standard deviations')))
    return found


def document(base, result, rows, *, manifest, commit, computed, tables=None, checked=None,
             ours=placing.OURS, names=NAMES, club_labels=None):
    """The season file for one comparison. `base` is an earlier file of that season, for its clubs and tables.

    `result` is in the form JSON keeps. Give `checked`, the last file with every check, when only the comparison was fitted again."""
    year, usual, evidence = int(base['season'][:4]), result['usual'], result['ledger']['divisions']
    labels = {row['club']: row['label'] for row in inputs.read_csv(inputs.ROOT / 'season-2026-v1' / 'rosters.csv')}
    labels |= read_json(Path(__file__).with_name('season_facts.json'))['clubs']
    if club_labels:
        labels.update(club_labels)
    codes = {name: code for code, name in names.items()}
    ids = {codes[row['name']]: row['id'] for row in base['divisions']}
    index = {id: ours.index(code) for code, id in ids.items()}
    target = [f for f, *_ in rows if f.season == year and f.competition in names.keys() | CUPS]
    played = Counter(f.competition for f in target)
    ends = {name: np.array(usual[name]) / 100 for name in ('range', 'gap')}

    def estimate(value, name, *at):
        low, high = ends[name][(slice(None), *at)].tolist()
        return {'value': value / 100, 'low': low, 'high': high}

    earlier = {row['id']: row['checks'] for row in checked['divisions']} if checked else {}
    listed = []
    for row in base['divisions']:
        i, code = index[row['id']], codes[row['name']]
        clubs = {slug(known(club)) for f in target if f.competition == code for club in (f.home, f.away)}
        if clubs != {club['id'] for club in row['clubs']}:
            raise ValueError(f'{row["name"]} has other clubs')
        joined, old = evidence[code], row['evidence']['domestic']
        cancelled = old.get('cancelled', 0)
        if type(cancelled) is not int or cancelled < 0:
            raise ValueError(f'Invalid cancellation count for {row["name"]}')
        remaining = old['expected'] - len(old['notes']) - played[code] - cancelled
        if remaining < 0:
            raise ValueError(f'The matches and notes of {row["name"]} do not add up')
        domestic = {'expected': old['expected'], 'used': played[code], 'notes': old['notes']}
        if cancelled:
            domestic['cancelled'] = cancelled
        if remaining:
            domestic['remaining'] = remaining
        found = [links(result, code) if c['id'] == 'direct-links' else c for c in earlier[row['id']]] if checked else division_checks(result, code, labels, ours=ours, names=names)
        listed.append({key: row[key] for key in ('id', 'name', 'country', 'tier', 'clubs')} | {
            'whole': estimate(usual['share'][i], 'range', i),
            'rank': {'best': int(usual['places'][0][i]), 'worst': int(usual['places'][1][i]), 'of': len(index)},
            'unresolved': any(c['status'] != 'pass' for c in found), 'checks': found,
            'finalTable': tables[row['id']] if tables else row['finalTable'],
            'evidence': {
                'domestic': domestic,
                'window': {'from': f'{year - 4}/{(year - 3) % 100:02d}', 'to': base['season']},
                'direct': joined['direct'] | {'ownClubs': len(joined['direct']['ownClubs'])},
                'opponents': sorted(({**o, 'name': names[o['name']], 'division': ids[o['name']]} for o in joined['opponents']), key=lambda o: o['division']),
                'outside': joined['outside'],
                'largest': joined['largest'] | {'clubs': sorted(labels[known(club)] for club in joined['largest']['clubs'])},
            }})
    pairs = []
    for a, b in ((p['a'], p['b']) for p in base['pairs']):
        i, j = index[a], index[b]
        ahead, behind = usual['ahead'][i][j], usual['ahead'][j][i]
        pairs.append({'a': a, 'b': b, 'status': 'a_stronger' if ahead >= placing.CLAIM else 'b_stronger' if behind >= placing.CLAIM else 'not_separated',
                      'gap': estimate(usual['share'][i] - usual['share'][j], 'gap', i, j), 'aAhead': ahead, 'bAhead': behind})
    return {'version': 1, 'kind': 'experimental', 'season': base['season'],
            'inputsFrom': min(f.day for f, *_ in rows).isoformat(), 'cutoff': max(f.day for f in target).isoformat(), 'computedOn': computed,
            'counted': {'leagues': sum(played[code] for code in names), 'uefa': sum(played[name] for name in CONTINENTAL), 'cups': sum(played[name] for name in CROSS_TIER)},
            'model': {'commit': commit, 'inputManifest': manifest, 'draws': 2 * placing.DRAWS},  # one set for each UEFA effect
            'divisions': listed, 'pairs': pairs} | ({'checkedTo': checked['cutoff']} if checked and checked['model']['inputManifest'] != manifest else {})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('season', type=int, choices=placing.SEASONS)
    for name in ('result', 'old', 'new'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = read_json(args.result)
    if result['season'] != args.season or not result['checks_passed'] or result['made']['input'] != INPUT:
        parser.error('This season has no result that passed')
    rows, *_ = placing.read(INPUT, args.season)
    found = document(read_json(args.old), result, rows, manifest=INPUT, commit=result['made']['commit'], computed='2026-12-29')
    if any(row['unresolved'] for row in found['divisions']) or result['ledger']['divisions'] != json.loads(json.dumps(ledger(rows)['divisions'])):
        raise ValueError('The checks disagree with the saved result')
    json_file(args.new, found)


if __name__ == '__main__':
    main()
