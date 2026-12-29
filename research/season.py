"""Rank the nine divisions for 2025/26, or for 2026/27 so far, with the registered model and later matches.

This repeats the provisional 2024/25 calculation at a later date. It is not a new test: the model already failed its
thirds check, and we had seen the results before running this.
"""

import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from typing import NamedTuple
import unicodedata

os.environ['OPENBLAS_NUM_THREADS'] = '3'

import numpy as np

from model import fits, inputs, placement
from model.sampler import KEEP_EVERY
from model.strength import ELO_UNIT, Network


class Inputs(NamedTuple):
    folder: str
    manifest: str
    matches: int
    finished: bool


SEASONS = {
    2025: Inputs('season-2025-v1', 'bfad7696d6ee9e5e4b0c370972faf49954dff0fda2cec425e2c2376924e13c46', 23_329, True),
    2026: Inputs('season-2026-v1', 'a674bcf679c3147e80c6effb00bd4afacf29b2993a0bfbaacb2fe7c61e702ecc', 25_168, False),
}
RESULTS = {'home win': 0, 'draw': 1, 'away win': 2}
FACTS = Path(__file__).with_name('season_facts.json')


def label(season):
    return f'{season}/{(season + 1) % 100:02d}'


def load(season, given=None):
    """Every main-phase match from 2020/21 on in the model's order, with its 90-minute result.

    `given` replaces the season's fixed match list with a later one."""
    given = given or SEASONS[season]
    data = inputs.ROOT / given.folder
    inputs.verify_manifest(data, given.manifest, 'outputs', ('fixtures.csv', 'rosters.csv'))
    membership = inputs.roster_lookup(data / 'rosters.csv')
    matches = inputs.read_schedule(data / 'fixtures.csv', membership, range(2020, season + 1))
    results = {tuple(row[key] for key in ('date', 'competition', 'home', 'away')): RESULTS[row['result']]
               for row in inputs.read_csv(data / 'fixtures.csv')}
    matches = tuple(sorted(matches, key=placement.fixture_key))
    if len(matches) != given.matches or any(match.phase != 'main' for match in matches):
        raise ValueError('Expected every main-phase match of these seasons and nothing else')
    return matches, np.array([results[placement.fixture_key(match)] for match in matches]), membership


def plan(divisions, cuts):
    """The registered checks without the qualifying rounds, which were a report-only comparison."""
    return tuple(fit for fit in placement.fit_plan(divisions, cuts) if fit.stream != 'qualifiers')


def settings(fit, masks, output):
    """What one planned fit removes, fixes and shifts."""
    return {'keep': masks.get(fit.stream),
            'fixed_coordinates': fits.load_fit(output / '1-full.npz')[1]['map_center'] if fit.purpose == 7 else None,
            'shifts': {fit.division: fit.sign * placement.STARTING_SHIFT / ELO_UNIT} if fit.division else None}


def run(season, output, given=None, *, only_ranking=False):
    """Save the full fit first, then every check. An interrupted run continues where it stopped."""
    given = given or SEASONS[season]
    matches, results, membership = load(season, given)
    divisions = tuple(sorted(set(membership.values())))
    ledger, masks = placement.cut_ledger(matches, divisions)
    output.mkdir(parents=True, exist_ok=True)
    placement.json_file(output / 'ledger.json', ledger)
    for fit in plan(divisions, ledger['cuts'])[:1 if only_ranking else None]:
        try:
            saved = fits.run_fit(matches, results, membership, season, output=output / f'{fit.key}.npz',
                                 input_manifest=given.manifest, purpose=fit.purpose, stream=fit.stream,
                                 **settings(fit, masks, output))
            print(fit.key, round(saved['seconds']), 'seconds', flush=True)
        except fits.sampler.SamplerFitError as error:
            print(fit.key, 'needs review:', error, flush=True)
            if not fit.report_only:
                raise


def engine(commit):
    """The Git trees of the model and its requirements at one commit."""
    return subprocess.run(['git', 'rev-parse', f'{commit}:model', f'{commit}:requirements-nuts.txt'], cwd=FACTS.parent, check=True, capture_output=True, text=True).stdout


def check_identity(season, manifest, identity, fit, matches, results, membership, network, chosen):
    """Refuse a saved fit of other matches, another check or another season, even if its figures have the right shape."""
    keep, fixed = chosen['keep'], chosen['fixed_coordinates']
    rows = results if keep is None else results[keep]
    expected = {
        'input_manifest': manifest, 'final_season': season, 'stream': fit.stream, 'synthetic': False,
        'seed': fits.seed_words(fit.purpose, season, fit.stream),
        'fixture_count': len(rows), 'outcomes_sha256': sha256(rows.astype('<i4').tobytes()).hexdigest(),
        'keep_sha256': None if keep is None else sha256(keep.tobytes()).hexdigest(),
        'shifts': chosen['shifts'] or {}, 'fixed_coordinates': None if fixed is None else fixed.tolist(),
        'fixtures_sha256': sha256(json.dumps([asdict(match) for match in matches], default=str).encode()).hexdigest(),
        'membership_sha256': sha256(json.dumps(sorted(membership.items())).encode()).hexdigest(),
        'state_keys': [list(key) for key in network.index],
    }
    wrong = [key for key, value in expected.items() if identity[key] != value]
    if not identity['source']['working_tree_clean'] or engine(identity['source']['commit']) != engine('HEAD'):
        wrong.append('source')
    if wrong:
        raise ValueError(f'{fit.key} is a different fit: {", ".join(wrong)}')


def alphabetical(name):
    return unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().casefold()


def direct_links(check, evidence):
    matches = evidence['direct']['matches']
    return check | {'status': 'pass' if matches else 'fail', 'values': [check['values'][0] | {'value': str(matches)}]}


def export(season, output, given=None, *, tables=None, checked=None):
    """The figures the site shows, in the same shape as the 2024/25 ranking.

    A later match list brings its own `tables`. Give `checked`, the last export with every check, to update only the ranking."""
    given = given or SEASONS[season]
    matches, results, membership = load(season, given)
    divisions = tuple(sorted(set(membership.values())))
    network = Network(matches, membership, season)
    ledger, masks = placement.cut_ledger(matches, divisions)
    chosen = plan(divisions, ledger['cuts'])[:1 if checked else None]
    for fit in chosen:
        identity = fits.read_metadata(output / f'{fit.key}.npz')['identity']
        check_identity(season, given.manifest, identity, fit, matches, results, membership, network, settings(fit, masks, output))
    if checked:  # counting direct matches needs no fit, so that check is always current
        checks = {row['id']: [direct_links(check, ledger['divisions'][row['name']]) if check['id'] == 'direct-links' else check for check in row['checks']]
                  for row in checked['divisions']}
    else:
        decisions = placement.division_decisions(ledger, chosen, placement.read_results(output, chosen, divisions), synthetic=False)
        checks = {placement.slug(name): row['checks'] for name, row in decisions.items()}
    metadata, arrays = fits.load_fit(output / '1-full.npz')
    states = arrays['chain_states'][:, ::KEEP_EVERY].reshape(-1, len(network.index))
    figures = placement.release_arrays(network, states)
    whole = {placement.slug(name): figures[f'shared__{placement.slug(name)}__whole'] for name in divisions}
    compared = placement.joint_comparisons(whole, whole)
    labels = {(int(row['season']), row['club']): row['label'] for row in inputs.read_csv(inputs.ROOT / given.folder / 'rosters.csv')}
    known = placement.read_json(FACTS)
    facts, names = known['seasons'][str(season)], {club: text for (_, club), text in sorted(labels.items())} | known['clubs']
    if unnamed := {club for clubs in network.rosters.values() for club in clubs} - known['clubs'].keys():
        raise ValueError(f'No display name for {sorted(unnamed)}')
    played = Counter(match.competition for match in matches if match.season == season)
    listed = []
    for name in sorted(divisions, key=alphabetical):
        key, row = placement.slug(name), ledger['divisions'][name]
        clubs, size = network.rosters[name], len(network.rosters[name])
        notes = facts['domesticNotes'].get(key, [])
        remaining = size * (size - 1) - played[name] - len(notes)
        if remaining < 0 or remaining and given.finished:
            raise ValueError(f'The matches and notes of {name} do not add up')
        country, = {club.split(':')[0] for club in clubs}
        listed.append({
            'id': key, 'name': name, 'country': placement.COUNTRIES[country],
            'tier': 2 if name in {'Championship', 'Segunda'} else 1, 'whole': placement.estimate(whole[key]), 'rank': compared['rank'][key],
            'unresolved': any(check['status'] != 'pass' for check in checks[key]),
            'clubs': sorted(({'id': placement.slug(club), 'name': names[club],
                              'newcomer': (season - 1, club) not in membership} for club in clubs),
                            key=lambda club: alphabetical(club['name'])),
            'checks': checks[key], 'finalTable': (tables or facts['tables'])[key],
            'evidence': {
                'domestic': {'expected': size * (size - 1), 'used': played[name], 'notes': notes} | ({'remaining': remaining} if remaining else {}),
                'window': {'from': '2020/21', 'to': label(season)},
                'direct': {**row['direct'], 'ownClubs': len(row['direct']['ownClubs'])},
                'opponents': row['opponents'], 'outside': row['outside'],
                'largest': {**row['largest'], 'clubs': sorted(names[club] for club in row['largest']['clubs'])},
            },
        })
    days = [match.day for match in matches]
    uefa, cups = (sum(played[name] for name in names) for names in (inputs.CONTINENTAL, inputs.CROSS_TIER))
    return {
        'version': 1, 'kind': 'provisional', 'season': label(season),
        'inputsFrom': min(days).isoformat(), 'cutoff': max(days).isoformat(), 'computedOn': metadata['computed_on'],
        'counted': {'leagues': sum(played[name] for name in divisions), 'uefa': uefa, 'cups': cups},
        'model': {'commit': metadata['identity']['source']['commit'], 'inputManifest': given.manifest, 'draws': len(states)},
        'divisions': listed, 'pairs': compared['pairs'],
    } | ({'checkedTo': checked['cutoff']} if checked and checked['model']['inputManifest'] != given.manifest else {})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=('run', 'export'))
    parser.add_argument('season', type=int, choices=SEASONS)
    parser.add_argument('folder', type=Path, help='Where the fits are saved')
    parser.add_argument('output', type=Path, nargs='?', help='The JSON file to write')
    args = parser.parse_args()
    if args.step == 'run':
        run(args.season, args.folder)
    else:
        placement.json_file(args.output, export(args.season, args.folder))


if __name__ == '__main__':
    main()
