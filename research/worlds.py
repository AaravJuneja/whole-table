"""Known-answer worlds for the league comparison. EXPERIMENTS.md holds the limits, the seed and the hash of the input.

  python -m research.worlds run <folder> <seed> <scenario> <first world> <last world>
  python -m research.worlds judge <folder> <seed> <commit> <worlds of scenario 1> <2> <3>

The input holds the 2020/21 to 2024/25 schedule without its results, and the settings of the real fit with their uncertainty.
"""

import json
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np

from model.inputs import CONTINENTAL, Fixture, digest
from . import known
from .fresh import ROOT, write


INPUT = ROOT / '.pilot-local' / 'sealed' / 'worlds.json'
OURS = ('E0', 'E1', 'D1', 'I1', 'F1', 'N1', 'P1', 'SP1', 'SP2')
LEVEL, CLOSE, EFFECT = 100, 50, 50  # Elo points: spread of first-season leagues, a close pair, and the larger UEFA effect
PAIRS = [(i, j) for i in range(len(OURS)) for j in range(i)]


def read():
    held = json.loads(INPUT.read_text())
    rows = [(Fixture(year, date.fromisoformat(day), *rest), 0, 0. if shots else None) for year, day, *rest, shots in held['schedule']]
    centers = {tuple(k.split('|')): v for k, v in held['centers'].items()}
    return rows, defaultdict(lambda: 1, held['tiers']), *(np.array(held[k]) for k in ('settings', 'curvature', 'cover')), centers


def trouble(scenario, rows, rng):
    """What goes wrong in a scenario: the true spread of clubs in each division, and a change to the random numbers of new states."""
    if scenario == 1:
        return {}, None
    if scenario == 3:
        def english(net, noise, fresh, x):
            size = np.exp(net.settings(x)[4])
            noise.update({k: 50 / known.ELO / size if k[1] == 'ENG' else 0. for k in fresh if k[0] == 'abroad'})
        return {}, english
    seen = Counter(c for f, *_ in rows if f.competition in CONTINENTAL for c in (f.home, f.away))
    divisions = sorted({f.home_division for f, *_ in rows if f.home_division})
    spreads = {d: float(np.exp(rng.uniform(np.log(.7), np.log(1.4)))) for d in divisions}
    odd, sign, first = OURS[rng.integers(9)], rng.choice((-1, 1)), min(f.season for f, *_ in rows)

    def several(net, noise, fresh, x):
        scale, groups = net.prior(x)[2], defaultdict(list)
        for k in fresh:
            if k[0] == 'club' and k[1:] in net.membership:
                groups[net.membership[k[1:]]].append(k)
        for d, keys in groups.items():
            # Clubs that play in Europe tend to be the stronger ones.
            order = sorted(keys, key=lambda k: -(np.log1p(seen[k[2]]) + .5 * rng.standard_normal()))
            noise.update(zip(order, sorted((noise[k] for k in keys), reverse=True)))
            if d == odd and net.final_season > first:
                noise.update({k: noise[k] + sign * 75 / known.ELO / scale[net.index[k]] for k in keys if net.membership.get((k[1] - 1, k[2])) != d})
    return spreads, several


def world(scenario, number, seed):
    rows, tiers, real, curvature, cover, centers = read()
    rng, fitting = (np.random.default_rng(s) for s in np.random.SeedSequence([seed, scenario, number]).spawn(2))
    x = real + np.linalg.cholesky(cover) @ rng.standard_normal(len(real))
    spreads, change = trouble(scenario, rows, rng)
    results, share, means = known.invent(rows, OURS, tiers, x, spreads, rng, change, centers, LEVEL)
    one, strength, fitted, learned = known.figures(results, OURS, tiers, fitting, start=real, curvature=curvature, cover=cover)
    two = known.compare(results, OURS, tiers, fitted, fitting, spreads=learned, effect=EFFECT / known.ELO, cover=cover)[0]
    strength = strength - strength.mean(1, keepdims=True)
    found, alone = known.verdict(one, two), known.verdict(one)
    return dict(share=share.tolist(), means=(means - means.mean()).tolist(), estimate=strength.mean(0).tolist(), sd=strength.std(0).tolist(),
                draw=float(np.mean([r[1] == 0 for r in results])), settings=(fitted - x).tolist(), effect=float(np.exp(fitted[4])),
                share_range=found['share'].tolist(), gap=found['gap'].tolist(), ahead=found['ahead'].tolist(), alone=alone['share'].tolist())


def run(folder, seed, scenario, first, last):
    git = lambda *a: subprocess.run(['git', *a], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    if git('status', '--porcelain'):
        raise ValueError('Commit the code first')
    made = dict(commit=git('rev-parse', 'HEAD'), input=digest(INPUT), seed=seed)
    folder.mkdir(parents=True, exist_ok=True)
    for number in range(first, last + 1):
        path = folder / f'{scenario}-{number}.json'
        if path.exists():
            continue
        row, began = dict(scenario=scenario, world=number, made=made), time.time()
        try:
            row |= world(scenario, number, seed)
        except (ArithmeticError, np.linalg.LinAlgError, RuntimeError, ValueError) as error:
            row['error'] = str(error)
        write(path, row)
        print(scenario, number, row.get('error', ''), f'{time.time() - began:.0f} s', flush=True)


def judge(folder, seed, commit, scenario, planned):
    """The published limits for one scenario. A failed or missing world counts as not covered."""
    rows = [json.loads(p.read_text()) if (p := folder / f'{scenario}-{n}.json').exists() else dict(error='missing') for n in range(planned)]
    made = dict(commit=commit, input=digest(INPUT), seed=seed)
    if any((r['scenario'], r['world'], r['made']) != (scenario, n, made) for n, r in enumerate(rows) if r.get('error') != 'missing'):
        raise ValueError('A world is not the planned one')
    good = [r for r in rows if 'error' not in r]
    a = {k: np.array([r[k] for r in good]) for k in ('share', 'means', 'share_range', 'gap', 'ahead', 'alone', 'estimate', 'sd', 'draw')}
    lost = planned - len(good)
    held = lambda ends, true: np.concatenate([(ends[:, 0] <= true) & (true <= ends[:, 1]), np.zeros((lost, true.shape[1]), bool)])
    gaps = lambda v: np.stack([v[:, i] - v[:, j] for i, j in PAIRS], 1)
    inside, pairs = held(a['share_range'], a['share']), held(np.stack([a['gap'][:, :, i, j] for i, j in PAIRS], 2), gaps(a['share']))
    each = inside.mean(1)
    coverage = each.mean() - 1.645 * each.std(ddof=1) / planned**.5
    up, down = (np.stack([a['ahead'][:, i, j] >= .955 for i, j in pairs_], 1) for pairs_ in (PAIRS, [(j, i) for i, j in PAIRS]))
    wrong, near = up & (gaps(a['share']) <= 0) | down & (gaps(a['share']) >= 0), abs(gaps(a['means'])) < CLOSE
    rate, top = ratio((wrong & near).sum(1), near.sum(1))
    passed = dict(coverage=coverage >= .85, floor=min(inside.mean(0).min(), pairs.mean(0).min()) >= .8, claims=top <= .05, failures=lost <= planned // 100)
    return dict(worlds=planned, lost=lost, coverage=each.mean(), coverage_bound=coverage, divisions=dict(zip(OURS, inside.mean(0).round(3).tolist())),
                lowest_pair=pairs.mean(0).min(), close_pairs=int(near.sum()), close_claims=int(((up | down) & near).sum()), close_wrong=int((wrong & near).sum()), wrong_rate=rate,
                wrong_bound=top, claims=int((up | down).sum()), wrong=int(wrong.sum()), fitted_effect_only=held(a['alone'], a['share']).mean(),
                error_over_sd=np.sqrt((((a['estimate'] - a['means']) / a['sd'])**2).mean()), draws=[a['draw'].min(), a['draw'].max()],
                limits={k: bool(v) for k, v in passed.items()}, passed=all(passed.values()))


def ratio(part, whole):
    """A ratio of sums and its one-sided 95% upper bound, with worlds as clusters. No event at all gives 3 over the number of worlds."""
    part, whole = np.asarray(part, float), np.asarray(whole, float)
    found, n = part.sum() / whole.sum(), len(part)
    return found, 3 / n if not part.any() else found + 1.645 * np.sqrt(n / (n - 1) * ((part - found * whole)**2).sum()) / whole.sum()


def main():
    step, folder, seed, *rest = sys.argv[1:]
    if step == 'run':
        run(Path(folder), int(seed), *map(int, rest))
    else:
        for scenario, planned in enumerate(map(int, rest[1:]), 1):
            if planned:
                print(scenario, json.dumps(judge(Path(folder), int(seed), rest[0], scenario, planned), indent=1, default=float))


if __name__ == '__main__':
    main()
