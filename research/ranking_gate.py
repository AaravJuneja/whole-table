# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Require approval for a large move from the last deployed ranking."""

import argparse
from hashlib import sha256
import json
from pathlib import Path


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def fit(ranking):
    return {'model': ranking['model'], 'shares': {row['id']: row['whole']['value'] for row in ranking['divisions']}}


def approval(candidate, baselines):
    """Return an approval token and the largest changes that require it, or no token for a small move.

    Include unfinished deployments as baselines: a failed client call doesn't prove the Worker stayed on the old version.
    Only baselines with a large move contribute, so retrying an approved deploy doesn't invalidate its own token.
    """
    target = fit(candidate)
    names = {row['id']: row['name'] for row in candidate['divisions']}
    large, affected = set(), {}
    for ranking in baselines:
        prior = fit(ranking)
        if prior['shares'].keys() != target['shares'].keys():
            raise ValueError('The deployed ranking covers different leagues')
        for league, value in target['shares'].items():
            change = value - prior['shares'][league]
            # Ignore the floating-point rounding error when the change is exactly three points.
            if abs(change) > .03 + 1e-12:
                large.add(digest(prior))
                name = names[league]
                if abs(change) > abs(affected.get(name, 0)):
                    affected[name] = change
    return (digest([target, sorted(large)])[:16] if large else None), {name: round(100 * change, 2) for name, change in affected.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('published', type=Path)
    parser.add_argument('pending', type=Path)
    parser.add_argument('--approve', help='Token for this ranking and its deployment baseline')
    args = parser.parse_args()
    if not args.published.is_file():
        raise SystemExit(f'Missing {args.published}. Recover the ranking from the last confirmed deployment before publishing.')
    candidate = json.loads(args.candidate.read_text(encoding='utf-8'))
    previous = (json.loads(path.read_text(encoding='utf-8')) for path in (args.published, *sorted(args.pending.glob('*.json'))))
    token, moves = approval(candidate, previous)
    if token is not None and token != args.approve:
        raise SystemExit(f'League moves over 3 points. Review this ranking and retry with --approve {token}. Changes: {moves}')


if __name__ == '__main__':
    main()
