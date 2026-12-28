# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Update a saved ranking fit with a few new matches, without fitting again.

Every saved draw of the club strengths gets a weight: how well it predicts the new results. Reading the ranking from the
weighted draws gives what a full fit would, as long as enough draws still matter. When too few do, only a full fit will do.
`trial` compares the two on past weeks, against the limits published in EXPERIMENTS.md.
"""

import argparse
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path

from research import season as ranking

import numpy as np
from arviz_stats.base import array_stats

from model import fits, placement
from model.inputs import CONTINENTAL
from model.strength import Network, log_probability


SHAPE, SHARE = .5, .125  # the most uneven weights we accept, and the smallest effective share of the draws
DRAWS = 2000
SEED = 20261229
WEEKS = date(2026, 11, 2), date(2026, 11, 23), date(2026, 12, 7)  # each Monday to Sunday
MIDDLE, ENDS, PLACES, NEAR = .0075, .015, 1, .02


class FitNeeded(ValueError):
    """The new matches need a full fit."""


def weigh(network, states, matches, results):
    """The weight of each draw after the new results, with the shape and effective share that decide whether to trust them."""
    for match in matches:
        clubs = [('club', match.season, club) for club in (match.home, match.away)]
        clubs += [('europe', club) for club in (match.home, match.away) if match.competition in CONTINENTAL]
        if missing := [key for key in clubs if key not in network.index]:
            raise FitNeeded(f'Not in the saved fit: {missing}')
    design, threshold = network.match_design(matches)
    logs = log_probability(design @ states.T, states[:, threshold].T, np.asarray(results)[:, None]).sum(axis=0)
    smooth, shape = array_stats.psislw(-logs)
    weights = np.exp(smooth - np.max(smooth))
    weights /= weights.sum()
    return weights, float(shape), float(1 / (weights**2).sum() / len(weights))


def update(network, states, matches, results):
    """Draws of the ranking after the new matches, all with the same weight again."""
    if not matches:
        return states[::len(states) // DRAWS], None
    weights, shape, share = weigh(network, states, matches, results)
    if not (shape <= SHAPE and share >= SHARE):
        raise FitNeeded(f'{len(matches)} new matches leave too few draws: shape {shape:.2f}, effective share {share:.1%}')
    # Evenly spaced picks along the running total of the weights add less noise than picking at random.
    picks = (np.random.default_rng(SEED).random() + np.arange(DRAWS)) / DRAWS
    chosen = np.minimum(np.searchsorted(np.cumsum(weights), picks), len(weights) - 1)
    return states[chosen], {'matches': len(matches), 'shape': shape, 'share': share}


def table(network, states):
    """Every league's estimate, places and comparisons."""
    figures = placement.release_arrays(network, states)
    whole = {placement.slug(name): figures[f'shared__{placement.slug(name)}__whole'] for name in network.divisions}
    return {'whole': {name: placement.estimate(values) for name, values in whole.items()}, **placement.joint_comparisons(whole, whole)}


def differences(quick, full):
    """How far a quick update is from the full fit, in the units of the limits."""
    middle = max(abs(quick['whole'][name]['value'] - row['value']) for name, row in full['whole'].items())
    ends = max(abs(quick['whole'][name][end] - row[end]) for name, row in full['whole'].items() for end in ('low', 'high'))
    places = max(abs(quick['rank'][name][end] - row[end]) for name, row in full['rank'].items() for end in ('best', 'worst'))
    clear = [f"{a['a']}, {a['b']}" for a, b in zip(quick['pairs'], full['pairs'], strict=True)
             if a['status'] != b['status'] and min(abs(b[side] - placement.PAIR_LIMIT) for side in ('aAhead', 'bAhead')) > NEAR]
    return {'middle': middle, 'ends': ends, 'places': places, 'clear': clear,
            'passed': middle <= MIDDLE and ends <= ENDS and places <= PLACES and not clear}


def trial(folder, *, only_fit=False):
    """Fit the ranking as it stood after each day of three past weeks. Within a week, update each day to every later one."""
    given = ranking.SEASONS[2026]
    matches, results, membership = ranking.load(2026)
    folder.mkdir(parents=True, exist_ok=True)
    days = [[monday + timedelta(days=i) for i in range(7)] for monday in WEEKS]
    part = lambda day: [i for i, match in enumerate(matches) if match.day <= day]
    for day in sum(days, []):
        rows = part(day)
        fits.run_fit([matches[i] for i in rows], results[rows], membership, 2026, output=folder / f'{day}.npz', input_manifest=given.manifest)
        print('Fitted', day, len(rows), flush=True)
    if only_fit:
        return None
    rows = []
    for week in days:
        tables, quick = {}, []
        for i, first in enumerate(week):
            known = part(first)
            network = Network([matches[j] for j in known], membership, 2026)
            states = fits.load_fit(folder / f'{first}.npz')[1]['chain_states'].reshape(-1, len(network.index))
            tables[first] = table(network, update(network, states, [], [])[0])
            for last in week[i + 1:]:
                new = part(last)[len(known):]
                row = {'from': str(first), 'to': str(last), 'matches': len(new),
                       'uefa': sum(matches[j].competition in CONTINENTAL for j in new)}
                try:
                    updated, quality = update(network, states, [matches[j] for j in new], results[new])
                    quick.append((first, last, row | (quality or {}), table(network, updated)))
                except FitNeeded as error:
                    quick.append((first, last, row | {'refused': str(error)}, None))
        for first, last, row, found in quick:
            row['unchanged'] = differences(tables[first], tables[last])  # what leaving the old table up would have cost
            rows.append(row if found is None else row | differences(found, tables[last]))
    return report(rows)


def report(rows):
    used = [row for row in rows if 'refused' not in row]
    return {'limits': {'shape': SHAPE, 'share': SHARE, 'middle': MIDDLE, 'ends': ENDS, 'places': PLACES, 'near': NEAR},
            'trials': len(rows), 'used': len(used), 'failed': sum(not row['passed'] for row in used),
            'passed': len(used) >= 20 and all(row['passed'] for row in used),
            'refused': Counter('refused' in row for row in rows)[True], 'rows': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='Where the trial fits are saved')
    parser.add_argument('output', type=Path, nargs='?', help='The JSON file to write. Without it, only the fits run')
    args = parser.parse_args()
    found = trial(args.folder, only_fit=args.output is None)
    if args.output:
        placement.json_file(args.output, found)
        print(json.dumps({key: value for key, value in found.items() if key != 'rows'}))


if __name__ == '__main__':
    main()
