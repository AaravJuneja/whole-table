"""Write the provisional league order from the registered run that failed its thirds check."""

import argparse
import json
from pathlib import Path

import numpy as np

from model.placement import digest, estimate, joint_comparisons, read_json


def provisional(findings, metadata, whole):
    """All nine divisions, whatever their own checks say. `whole` holds aligned draws by division ID."""
    run = findings['model']
    if (findings['kind'] != 'findings' or metadata['synthetic'] or metadata['commit'] != run['commit']
            or metadata['input_manifest'] != run['inputManifest'] or metadata['draws'] != run['draws']):
        raise ValueError('The draws and the findings come from different runs')
    if (whole.keys() != {row['id'] for row in findings['divisions']}
            or any(draws.shape != (run['draws'],) for draws in whole.values())):
        raise ValueError('Expected every draw of every division')
    compared = joint_comparisons(whole, whole)
    divisions = [{
        'id': row['id'], 'whole': estimate(whole[row['id']]), 'rank': compared['rank'][row['id']],
        'unresolved': any(check['status'] != 'pass' for check in row['checks']),
    } for row in findings['divisions']]
    return {'commit': run['commit'], 'draws': run['draws'], 'divisions': divisions, 'pairs': compared['pairs']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('findings', type=Path)
    parser.add_argument('placement', type=Path, help='The completed placement directory')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    draws = args.placement / 'release-draws.npz'
    if digest(draws) != read_json(args.placement / 'complete.json')[draws.name]:
        parser.error('The saved draws do not match the completed run')
    with np.load(draws, allow_pickle=False) as arrays:
        metadata = json.loads(str(arrays['metadata']))
        whole = {row['id']: arrays[f"shared__{row['id']}__whole"] for row in metadata['divisions'].values()}
    document = provisional(read_json(args.findings), metadata, whole)
    args.output.write_text(json.dumps(document, indent=1) + '\n')


if __name__ == '__main__':
    main()
