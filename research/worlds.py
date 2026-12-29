"""Known-answer worlds for the league comparison. EXPERIMENTS.md holds the limits, the seed and the hash of the input.

  python -m research.worlds plan <seed>
  python -m research.worlds run <seed> <scenario> <first world> <last world>
  python -m research.worlds judge <seed>

`plan` saves the plan and prints its hash, binding the code, input, solver versions, seed and numbers of worlds.
`run` and `judge` refuse until EXPERIMENTS.md holds the saved plan's hash.
Worlds are saved in a folder named after that hash. `judge` closes a counted run: it needs every world, or `--missing` if some can never finish,
and afterwards no world can be added or changed.
With `--pilot`, before the seed, nothing needs publishing, the numbers of worlds are 20, 20 and 4, and the seed must be a pilot's.

The input holds the 2020/21 to 2024/25 schedule without its results, and the settings of the real fit with their uncertainty.
"""

import fcntl
from ctypes import CDLL, c_int
from hashlib import sha256
from importlib.metadata import version
import json
from os import environ
from platform import python_version
import subprocess
import sys
import time
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import numpy as np
import scipy

from model.inputs import CONTINENTAL, Fixture
from model.strength import PRIOR_LOCATION, PRIOR_SCALE
from . import known
from .fresh import ROOT, published, write


INPUT = ROOT / '.pilot-local' / 'sealed' / 'worlds.json'
OURS = ('E0', 'E1', 'D1', 'I1', 'F1', 'N1', 'P1', 'SP1', 'SP2')
HOME = ROOT / '.pilot-local' / 'worlds'
LEVEL, CLOSE, EFFECT = 100, 50, 50  # Elo points: spread of first-season leagues, a close pair, and the larger UEFA effect
COUNTED, PILOT = (200, 200, 100), (20, 20, 4)
PILOT_SEEDS = (2026122804,)
PAIRS = [(i, j) for i in range(len(OURS)) for j in range(i)]
THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'FLEXIBLAS_NUM_THREADS')


def versions():
    """Everything outside this repository that can change a number. It refuses more than one thread."""
    if any(environ.get(name) != '1' for name in THREADS):
        raise ValueError(f'Set all of {", ".join(THREADS)} to 1 before starting Python')
    from sksparse import cholmod
    from threadpoolctl import threadpool_info

    suitesparse = (c_int * 3)()
    CDLL(cholmod.__file__).SuiteSparse_version(suitesparse)
    blas = {Path(lib['filepath']).name: dict(version=lib['version'], threads=lib['num_threads'], backend=lib.get('current_backend'),
                                            architecture=lib.get('architecture'), threading=lib.get('threading_layer'))
            for lib in threadpool_info() if lib['user_api'] == 'blas'}
    if many := [name for name, lib in blas.items() if lib['threads'] != 1]:
        raise ValueError(f'More than one thread in {many}')
    # FlexiBLAS can load backends that do not expose a version query.
    for line in Path('/proc/self/maps').read_text().splitlines():
        library = Path(line.split(maxsplit=5)[-1])
        if library.is_absolute() and library.name.startswith(('libflexiblas', 'libblas', 'liblapack')) and library.name not in blas:
            blas[library.name] = dict(sha256=sha256(library.read_bytes()).hexdigest())
    return dict(python=python_version(), numpy=np.__version__, scipy=scipy.__version__,
                scikit_sparse=version('scikit-sparse'), suitesparse='.'.join(map(str, suitesparse)), blas=blas,
                gcc=subprocess.check_output(['gcc', '--version'], text=True).splitlines()[0])


def commit():
    git = lambda *a: subprocess.run(['git', *a], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    if git('status', '--porcelain'):
        raise ValueError('Commit the code first')
    return git('rev-parse', 'HEAD')


def plan(seed, planned):
    """What a run is bound to."""
    return dict(commit=commit(), input=sha256(INPUT.read_bytes()).hexdigest(), seed=seed, worlds=list(planned), versions=versions())


def token(made):
    return sha256(json.dumps(made, sort_keys=True).encode()).hexdigest()


def saved_plan(seed, planned, pilot):
    found = []
    for path in HOME.glob('*/plan.json'):
        made = json.loads(path.read_text())
        if (made['seed'], made['worlds']) != (seed, list(planned)):
            continue
        digest = token(made)
        if path.parent.name != digest[:12]:
            raise ValueError('The saved plan changed')
        if not pilot:
            try:
                published(digest)
            except ValueError:
                continue
        found.append((path.parent, made))
    if len(found) != 1:
        raise ValueError('Expected one saved pilot plan. Move the older folder away' if pilot else 'Save a plan and publish its digest in EXPERIMENTS.md first')
    return found[0]


def read(expected):
    body = INPUT.read_bytes()
    if sha256(body).hexdigest() != expected:
        raise RuntimeError('The input changed')
    held = json.loads(body)
    rows = [(Fixture(year, date.fromisoformat(day), *rest), 0, 0. if shots else None) for year, day, *rest, shots in held['schedule']]
    centers = {tuple(k.split('|')): v for k, v in held['centers'].items()}
    return rows, defaultdict(lambda: 1, held['tiers']), *(np.array(held[k]) for k in ('settings', 'curvature', 'cover')), centers


def trouble(scenario, rows, rng):
    """Scenario 2 uses each club's UEFA match count over the whole schedule as a proxy for strength."""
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


def try_cholmod(held, scenario, number, seed):
    try:
        return world(held, scenario, number, seed, fast=True)
    except (ArithmeticError, np.linalg.LinAlgError) as error:
        reason = f'{type(error).__name__}: {error}'
        print(scenario, number, f'CHOLMOD failed: {reason}; retrying with SciPy', file=sys.stderr, flush=True)
        return dict(cholmod_error=reason)


def world(held, scenario, number, seed, *, fast, points=known.MEMBERS):
    rows, tiers, real, curvature, cover, centers = held
    rng, fitting = (np.random.default_rng(s) for s in np.random.SeedSequence([seed, scenario, number]).spawn(2))
    x = real + np.linalg.cholesky(cover) @ rng.standard_normal(len(real))
    spreads, change = trouble(scenario, rows, rng)
    results, share, means = known.invent(rows, OURS, tiers, x, spreads, rng, change, centers, LEVEL)
    one, strength, fitted, learned = known.figures(results, OURS, tiers, fitting, start=real, curvature=curvature, cover=cover, fast=fast, points=points)
    two, larger_strength, _ = known.compare(results, OURS, tiers, fitted, fitting, spreads=learned, effect=EFFECT / known.ELO, cover=cover, fast=fast, points=points)
    if not all(np.isfinite(v).all() for v in (one, two, strength, larger_strength)):
        raise ArithmeticError('Non-finite world draws')
    strength = strength - strength.mean(1, keepdims=True)
    found, alone = known.verdict(one, two), known.verdict(one)
    values = dict(share=share, means=means - means.mean(), estimate=strength.mean(0), sd=strength.std(0),
                  draw=np.mean([r[1] == 0 for r in results]), settings=fitted - x, effect=known.ELO * np.exp(PRIOR_LOCATION[4] + PRIOR_SCALE[4] * fitted[4]),
                  share_range=found['share'], gap=found['gap'], ahead=found['ahead'], alone=alone['share'])
    if not all(np.isfinite(v).all() for v in (*values.values(), list(learned.values()))):
        raise ArithmeticError('Non-finite world results')
    return dict(solver='cholmod' if fast else 'scipy', spreads=learned, **{k: v.tolist() for k, v in values.items()})


@contextmanager
def held(folder):
    """One process at a time saves a world or closes the run."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / 'lock').open('w') as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield


def save(folder, path, row):
    with held(folder):
        if (folder / 'closed.json').exists():
            raise ValueError('This run is closed')
        if not path.exists():
            write(path, row)


def run(folder, made, scenario, first, last):
    if made['versions'] != versions():
        raise ValueError('Solver versions changed since planning this run')
    given = read(made['input'])
    for number in range(first, last + 1):
        path = folder / f'{scenario}-{number}.json'
        with path.with_suffix('.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            if (folder / 'closed.json').exists():
                raise ValueError('This run is closed')
            if path.exists():
                continue
            row, began = dict(scenario=scenario, world=number, made=made), time.time()
            args = given, scenario, number, made['seed']
            row |= try_cholmod(*args)
            if 'cholmod_error' in row:
                try:
                    row |= world(*args, fast=False)
                except (ArithmeticError, np.linalg.LinAlgError, RuntimeError, ValueError) as error:
                    row.update(solver='scipy', error=str(error))
            save(folder, path, row)
            print(scenario, number, row.get('error', ''), f'{time.time() - began:.0f} s', flush=True)


def collect(folder, made):
    """The planned worlds that exist, as the bytes of their files."""
    return {p.name: p.read_bytes() for k, n in enumerate(made['worlds'], 1) for i in range(n) if (p := folder / f'{k}-{i}.json').exists()}


def close(folder, made, missing):
    """Fix which worlds a counted run has before anyone sees a result, and return exactly those."""
    with held(folder):
        found, path = collect(folder, made), folder / 'closed.json'
        record, absent = dict(made=made, files={n: sha256(b).hexdigest() for n, b in found.items()}), sum(made['worlds']) - len(found)
        if not path.exists():
            if absent and not missing:
                raise ValueError(f'{absent} worlds have not run')
            write(path, record)
        if json.loads(path.read_text()) != record:
            raise ValueError('The worlds changed after the run was closed')
    return found


def judge(found, made, scenario):
    """The published limits for one scenario. A failed or missing world counts as not covered."""
    planned = made['worlds'][scenario - 1]
    rows = [json.loads(found[name]) if (name := f'{scenario}-{n}.json') in found else dict(error='missing') for n in range(planned)]
    if any((r['scenario'], r['world'], r['made']) != (scenario, n, made) for n, r in enumerate(rows) if r.get('error') != 'missing'):
        raise ValueError('A world is not the planned one')
    good = [r for r in rows if 'error' not in r]
    scipy_worlds = sum(r.get('solver') == 'scipy' for r in rows)
    if not good:
        return dict(worlds=planned, lost=planned, scipy_worlds=scipy_worlds, passed=False)
    a = {k: np.array([r[k] for r in good]) for k in ('share', 'means', 'share_range', 'gap', 'ahead', 'alone', 'estimate', 'sd', 'draw')}
    lost = planned - len(good)
    held = lambda ends, true: np.concatenate([(ends[:, 0] <= true) & (true <= ends[:, 1]), np.zeros((lost, true.shape[1]), bool)])
    gaps = lambda v: np.stack([v[:, i] - v[:, j] for i, j in PAIRS], 1)
    inside, pairs = held(a['share_range'], a['share']), held(np.stack([a['gap'][:, :, i, j] for i, j in PAIRS], 2), gaps(a['share']))
    each = inside.mean(1)
    coverage = each.mean() - 1.645 * each.std(ddof=1) / planned**.5 if planned > 1 else 0.
    up, down = (np.stack([a['ahead'][:, i, j] >= .955 for i, j in pairs_], 1) for pairs_ in (PAIRS, [(j, i) for i, j in PAIRS]))
    wrong, near = up & (gaps(a['share']) <= 0) | down & (gaps(a['share']) >= 0), abs(gaps(a['means'])) < CLOSE
    rate, top = ratio((wrong & near).sum(1), near.sum(1))
    passed = dict(coverage=coverage >= .85, floor=min(inside.mean(0).min(), pairs.mean(0).min()) >= .8, claims=top <= .05, failures=lost <= planned // 100)
    return dict(worlds=planned, lost=lost, scipy_worlds=scipy_worlds, coverage=each.mean(), coverage_bound=coverage, divisions=dict(zip(OURS, inside.mean(0).round(3).tolist())),
                lowest_pair=pairs.mean(0).min(), close_pairs=int(near.sum()), close_claims=int(((up | down) & near).sum()), close_wrong=int((wrong & near).sum()), wrong_rate=rate,
                wrong_bound=top, claims=int((up | down).sum()), wrong=int(wrong.sum()), fitted_effect_only=held(a['alone'], a['share']).mean(),
                error_over_sd=np.sqrt((((a['estimate'] - a['means']) / a['sd'])**2).mean()), draws=[a['draw'].min(), a['draw'].max()],
                limits={k: bool(v) for k, v in passed.items()}, passed=all(passed.values()))


def ratio(part, whole):
    """A ratio of sums and its one-sided 95% upper bound, with worlds as clusters. No event at all gives 3 over the number of worlds, and no rate if there was nothing to count."""
    part, whole = np.asarray(part, float), np.asarray(whole, float)
    n = len(part)
    if not part.any():
        return 0. if whole.any() else None, 3 / n
    found = part.sum() / whole.sum()
    if n == 1:
        return found, 1.
    return found, found + 1.645 * np.sqrt(n / (n - 1) * ((part - found * whole)**2).sum()) / whole.sum()


def main():
    step, *rest = sys.argv[1:]
    pilot, missing = '--pilot' in rest, '--missing' in rest
    seed, *rest = [v for v in rest if v not in ('--pilot', '--missing')]
    seed = int(seed)
    if (seed in PILOT_SEEDS) != pilot:
        raise ValueError('A pilot needs a pilot seed, and a counted run any other')
    planned = PILOT if pilot else COUNTED
    if step == 'plan':
        made = plan(seed, planned)
        digest = token(made)
        folder = HOME / digest[:12]
        with held(folder):
            path = folder / 'plan.json'
            if not path.exists():
                write(path, made)
            elif json.loads(path.read_text()) != made:
                raise ValueError('The saved plan changed')
        print(json.dumps(made), digest)
        return
    folder, made = saved_plan(seed, planned, pilot)
    if commit() != made['commit']:
        raise ValueError('The commit changed since planning this run')
    if step == 'run':
        run(folder, made, *map(int, rest))
    else:
        found = collect(folder, made) if pilot else close(folder, made, missing)
        for scenario in (1, 2, 3):
            print(scenario, json.dumps(judge(found, made, scenario), indent=1, default=float))


if __name__ == '__main__':
    main()
