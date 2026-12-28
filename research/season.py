"""Rank the nine divisions for 2025/26 with the registered model and one more season of matches.

This repeats the provisional 2024/25 calculation at a later date. It is not a new test: the model already failed its
thirds check, and we had seen the 2025/26 results before running this.
"""

import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import unicodedata

os.environ['OPENBLAS_NUM_THREADS'] = '3'

import numpy as np

from model import fits, inputs, placement
from model.sampler import KEEP_EVERY
from model.strength import ELO_UNIT, Network


SEASON = 2025
DATA = inputs.ROOT / 'season-2025-v1'
MANIFEST = 'bfad7696d6ee9e5e4b0c370972faf49954dff0fda2cec425e2c2376924e13c46'
RESULTS = {'home win': 0, 'draw': 1, 'away win': 2}
MATCHES = 23_329
FACTS = Path(__file__).with_name('season_facts.json')


def load():
    """Every main-phase match from 2020/21 to 2025/26 in the model's order, with its 90-minute result."""
    inputs.verify_manifest(DATA, MANIFEST, 'outputs', ('fixtures.csv', 'rosters.csv'))
    membership = inputs.roster_lookup(DATA / 'rosters.csv')
    matches = inputs.read_schedule(DATA / 'fixtures.csv', membership, range(2020, SEASON + 1))
    results = {tuple(row[key] for key in ('date', 'competition', 'home', 'away')): RESULTS[row['result']]
               for row in inputs.read_csv(DATA / 'fixtures.csv')}
    matches = tuple(sorted(matches, key=placement.fixture_key))
    if len(matches) != MATCHES or any(match.phase != 'main' for match in matches):
        raise ValueError('Expected every main-phase match of the six seasons and nothing else')
    return matches, np.array([results[placement.fixture_key(match)] for match in matches]), membership


def plan(divisions, cuts):
    """The registered checks without the qualifying rounds, which were a report-only comparison."""
    return tuple(fit for fit in placement.fit_plan(divisions, cuts) if fit.stream != 'qualifiers')


def settings(fit, masks, output):
    """What one planned fit removes, fixes and shifts."""
    return {'keep': masks.get(fit.stream),
            'fixed_coordinates': fits.load_fit(output / '1-full.npz')[1]['map_center'] if fit.purpose == 7 else None,
            'shifts': {fit.division: fit.sign * placement.STARTING_SHIFT / ELO_UNIT} if fit.division else None}


def run(output):
    """Save the full fit first, then every check. An interrupted run continues where it stopped."""
    matches, results, membership = load()
    divisions = tuple(sorted(set(membership.values())))
    ledger, masks = placement.cut_ledger(matches, divisions)
    output.mkdir(parents=True, exist_ok=True)
    placement.json_file(output / 'ledger.json', ledger)
    for fit in plan(divisions, ledger['cuts']):
        try:
            saved = fits.run_fit(matches, results, membership, SEASON, output=output / f'{fit.key}.npz',
                                 input_manifest=MANIFEST, purpose=fit.purpose, stream=fit.stream,
                                 **settings(fit, masks, output))
            print(fit.key, round(saved['seconds']), 'seconds', flush=True)
        except fits.sampler.SamplerFitError as error:
            print(fit.key, 'needs review:', error, flush=True)
            if not fit.report_only:
                raise


def check_identity(identity, fit, matches, results, membership, network, chosen):
    """Refuse a saved fit of other matches, another check or another season, even if its figures have the right shape."""
    keep, fixed = chosen['keep'], chosen['fixed_coordinates']
    rows = results if keep is None else results[keep]
    expected = {
        'input_manifest': MANIFEST, 'final_season': SEASON, 'stream': fit.stream, 'seed': fits.seed_words(fit.purpose, SEASON, fit.stream),
        'fixture_count': len(rows), 'outcomes_sha256': sha256(rows.astype('<i4').tobytes()).hexdigest(),
        'keep_sha256': None if keep is None else sha256(keep.tobytes()).hexdigest(),
        'shifts': chosen['shifts'] or {}, 'fixed_coordinates': None if fixed is None else fixed.tolist(),
        'fixtures_sha256': sha256(json.dumps([asdict(match) for match in matches], default=str).encode()).hexdigest(),
        'membership_sha256': sha256(json.dumps(sorted(membership.items())).encode()).hexdigest(),
        'state_keys': [list(key) for key in network.index],
    }
    wrong = [key for key, value in expected.items() if identity[key] != value]
    if wrong:
        raise ValueError(f'{fit.key} is a different fit: {", ".join(wrong)}')


def alphabetical(name):
    return unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().casefold()


def export(output):
    """The figures the site shows, in the same shape as the 2024/25 ranking."""
    matches, results, membership = load()
    divisions = tuple(sorted(set(membership.values())))
    network = Network(matches, membership, SEASON)
    ledger, masks = placement.cut_ledger(matches, divisions)
    chosen = plan(divisions, ledger['cuts'])
    for fit in chosen:
        identity = fits.read_metadata(output / f'{fit.key}.npz')['identity']
        check_identity(identity, fit, matches, results, membership, network, settings(fit, masks, output))
    decisions = placement.division_decisions(ledger, chosen, placement.read_results(output, chosen, divisions), synthetic=False)
    metadata, arrays = fits.load_fit(output / '1-full.npz')
    states = arrays['chain_states'][:, ::KEEP_EVERY].reshape(-1, len(network.index))
    figures = placement.release_arrays(network, states)
    whole = {placement.slug(name): figures[f'shared__{placement.slug(name)}__whole'] for name in divisions}
    compared = placement.joint_comparisons(whole, whole)
    labels = {(int(row['season']), row['club']): row['label'] for row in inputs.read_csv(DATA / 'rosters.csv')}
    facts = placement.read_json(FACTS)
    names = {club: label for (_, club), label in sorted(labels.items())} | facts['clubs']
    played = Counter(match.competition for match in matches if match.season == SEASON)
    listed = []
    for name in sorted(divisions, key=alphabetical):
        key, row = placement.slug(name), ledger['divisions'][name]
        clubs, size = network.rosters[name], len(network.rosters[name])
        checks, notes = decisions[name]['checks'], facts['domesticNotes'].get(key, [])
        if played[name] + len(notes) != size * (size - 1):
            raise ValueError(f'The matches and notes of {name} do not add up')
        country, = {club.split(':')[0] for club in clubs}
        listed.append({
            'id': key, 'name': name, 'country': placement.COUNTRIES[country],
            'tier': 2 if name in {'Championship', 'Segunda'} else 1, 'whole': placement.estimate(whole[key]), 'rank': compared['rank'][key],
            'unresolved': any(check['status'] != 'pass' for check in checks),
            'clubs': sorted(({'id': placement.slug(club), 'name': facts['clubs'][club],
                              'newcomer': (SEASON - 1, club) not in membership} for club in clubs),
                            key=lambda club: alphabetical(club['name'])),
            'checks': checks, 'finalTable': facts['tables'][key],
            'evidence': {
                'domestic': {'expected': size * (size - 1), 'used': played[name], 'notes': notes},
                'window': {'from': '2020/21', 'to': '2025/26'},
                'direct': {**row['direct'], 'ownClubs': len(row['direct']['ownClubs'])},
                'opponents': row['opponents'], 'outside': row['outside'],
                'largest': {**row['largest'], 'clubs': sorted(names[club] for club in row['largest']['clubs'])},
            },
        })
    days = [match.day for match in matches]
    return {
        'version': 1, 'kind': 'provisional', 'season': '2025/26',
        'inputsFrom': min(days).isoformat(), 'cutoff': max(days).isoformat(), 'computedOn': metadata['computed_on'],
        'model': {'commit': metadata['identity']['source']['commit'], 'inputManifest': MANIFEST, 'draws': len(states)},
        'divisions': listed, 'pairs': compared['pairs'],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=('run', 'export'))
    parser.add_argument('folder', type=Path, help='Where the fits are saved')
    parser.add_argument('output', type=Path, nargs='?', help='The JSON file to write')
    args = parser.parse_args()
    if args.step == 'run':
        run(args.folder)
    else:
        placement.json_file(args.output, export(args.folder))


if __name__ == '__main__':
    main()
