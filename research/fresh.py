"""Separate preparation, fitting and scoring for the 13-division experiment."""

import argparse
import csv
import io
import json
import os
import platform
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import numpy as np
import scipy

from model.inputs import Fixture, digest
from research.decision import evaluate
from research.domestic import VERSIONS, forecast


ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / '.pilot-local'
RAW = LOCAL / 'football-data-co-uk'
OLD = LOCAL / 'europe-history' / 'fresh-20261227'
RUN = LOCAL / 'domestic-20261227'
DEV = range(2004, 2008)
CONFIRM = range(2008, 2012)
CONTEXT = ('E0', 'E1', 'D1', 'I1', 'F1')
FRESH = ('E2', 'E3', 'EC', 'SC0', 'SC1', 'SC2', 'SC3', 'D2', 'I2', 'F2', 'B1', 'T1', 'G1')
TIERS = dict(zip(CONTEXT + FRESH, (1, 2, 1, 1, 1, 3, 4, 5, 1, 2, 3, 4, 2, 2, 2, 1, 1, 1), strict=True))
COUNTRY = dict(E='ENG', S='SCO', D='GER', I='ITA', F='FRA', B='BEL', T='TUR', G='GRE')
ALIAS = {'Raith': 'Raith Rvs', 'Yiannina': 'Giannina', 'Kalithea': 'Kallithea'}
COVERAGE = {DEV: (16040, 8, 49), CONFIRM: (17388, 8, 52)}  # matches, countries, division-seasons
SHOT_DIVISIONS = ('E2', 'E3', 'EC', 'SC0')
TOLERANCE = 1e-6
SOURCES = ('model/inputs.py', 'model/strength.py', 'research/domestic.py', 'research/decision.py',
           'research/fresh.py', 'requirements-nuts.txt')


def write(path, value):
    """Create a file whole or not at all, and never replace one."""
    text = json.dumps(value, sort_keys=True, allow_nan=False)
    with tempfile.NamedTemporaryFile('w', dir=path.parent) as part:
        part.write(text)
        part.flush()
        os.fsync(part.fileno())
        os.link(part.name, path)


def read(path, expected):
    if digest(path) != expected:
        raise ValueError(f'Changed file: {path.name}')
    return json.loads(path.read_text())


def identity():
    if not os.environ.get('OPENBLAS_NUM_THREADS'):
        raise ValueError('Set OPENBLAS_NUM_THREADS')
    return dict(versions=VERSIONS, code={file: digest(ROOT / file) for file in SOURCES},
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                threads=os.environ['OPENBLAS_NUM_THREADS'], architecture=platform.machine())


def raw_files(last):
    for year in range(2000, last + 1):
        for div in CONTEXT + FRESH:
            if div == 'EC' and year < 2005:
                continue
            folder = '2026-12-27-explore' if div in CONTEXT else '2026-12-27-fresh'
            yield year, div, RAW / folder / f'{div}-{year % 100:02d}{(year + 1) % 100:02d}.csv'


def manifest(last):
    return dict(identity=identity(), raw={p.name: digest(p) for _, _, p in raw_files(last)})


def fixture(year, key):
    day, div, home, away = key
    if div not in TIERS or not date(year, 7, 1) <= date.fromisoformat(day) < date(year + 1, 7, 1):
        raise ValueError('Invalid division or date')
    return Fixture(year, date.fromisoformat(day), div, 'Regular', home, away, div, div, 'nominal', 'main')


def parse(path, year, div):
    data = path.read_bytes()
    text = data.decode('utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'latin-1')
    for row in csv.DictReader(io.StringIO(text)):
        home, away = ((row.get(k) or row.get(short) or '').strip() for k, short in (('HomeTeam', 'HT'), ('AwayTeam', 'AT')))
        if not home and not away:
            continue
        if not home or not away or home == away:
            raise ValueError('Invalid teams')
        if div in CONTEXT and not (row['FTHG'] or '').strip():
            continue
        day = row['Date'].strip()
        played = datetime.strptime(day, '%d/%m/%Y' if len(day.split('/')[-1]) == 4 else '%d/%m/%y').date()
        key = [played.isoformat(), div, *(COUNTRY[div[0]] + ':' + ALIAS.get(c, c) for c in (home, away))]
        fixture(year, key)
        goals = [int(row[k]) for k in ('FTHG', 'FTAG')]
        if min(goals) < 0:
            raise ValueError('Invalid goals')
        shots = None
        if all((row.get(k) or '').strip() for k in ('HS', 'AS')):
            hs, a = (float(row[k]) for k in ('HS', 'AS'))
            if min(hs, a) < 0 or not hs.is_integer() or not a.is_integer():
                raise ValueError('Invalid shots')
            if hs + a:
                shots = float(np.log((hs + .5) / (a + .5)))
        yield key, max(-3, min(3, goals[0] - goals[1])), shots


def check_coverage(schedules, origins):
    seasons = {(y, key[1]) for y in origins for key in schedules[y]}
    found = sum(len(schedules[y]) for y in origins), len({COUNTRY[d[0]] for _, d in seasons}), len(seasons)
    if found != COVERAGE[origins]:
        raise ValueError(f'Unexpected coverage {found}')


def prepare(folder, years, frozen):
    """The only process that opens raw CSVs. No matches or numerical observations are printed."""
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / 'prepared.json').exists():
        raise ValueError('Already prepared')
    history = {y: [] for y in range(2000, max(years) + 1)}
    seen, membership = set(), {}
    for year, div, path in raw_files(max(years)):
        if digest(path) != frozen['raw'][path.name]:
            raise ValueError('Source changed')
        for key, margin, shots in parse(path, year, div):
            if tuple(key) in seen or any(membership.setdefault((year, c), div) != div for c in key[2:]):
                raise ValueError('Duplicate match or conflicting membership')
            seen.add(tuple(key))
            history[year].append((key, margin, shots))
    contents = {}
    for year in years:
        train = [(s, *r) for s in range(year - 4, year) for r in history[s]]
        targets = [(key, 1 - int(np.sign(g))) for key, g, _ in history[year]
                   if key[1] in FRESH and (key[1] != 'EC' or year >= 2007)]
        for kind, content in [('train', train), ('fixtures', [key for key, _ in targets]), ('scores', targets)]:
            contents[f'{year}-{kind}.json'] = content
    check_coverage({y: contents[f'{y}-fixtures.json'] for y in years}, years)
    hashes = {}
    for file, content in contents.items():
        (folder / file).unlink(missing_ok=True)  # left by an interrupted run
        write(folder / file, content)
        hashes[file] = digest(folder / file)
    write(folder / 'prepared.json', dict(frozen=frozen, files=hashes))
    return digest(folder / 'prepared.json')


def predict(rows, keys, year, name):
    train = [(fixture(s, k), g, shots) for s, k, g, shots in rows]
    if {f.season for f, _, _ in train} != set(range(year - 4, year)):
        raise ValueError('Wrong training window')
    targets = [fixture(year, k) for k in keys]
    try:
        p, thirds, hyper, gradient = forecast(train, targets, TIERS, year, name)
    except (ArithmeticError, np.linalg.LinAlgError) as error:
        # A numerical failure is a recorded result. Fits are deterministic, so it is never retried.
        return dict(keys=keys, failed=str(error))
    return dict(keys=keys, third=thirds, p=p.tolist(), hyper=hyper.tolist(), gradient=gradient)


def isolated_fit(folder, hashes, year, name):
    """Run one fit in a child that sees the code, Python and the two inputs sent over stdin."""
    bundle = []
    for kind in ('train', 'fixtures'):
        path = folder / f'{year}-{kind}.json'
        bundle.append(read(path, hashes[path.name]))
    visible = ['/usr', sys.base_prefix, Path.home() / '.cache' / 'uv', ROOT / 'model', ROOT / 'research',
               ROOT / 'requirements-nuts.txt']
    cmd = ['bwrap', '--unshare-all', '--die-with-parent', '--clearenv',
           '--setenv', 'OPENBLAS_NUM_THREADS', os.environ['OPENBLAS_NUM_THREADS'], '--dev', '/dev', '--proc', '/proc',
           '--symlink', 'usr/lib64', '/lib64', '--symlink', 'usr/lib', '/lib']
    for path in visible:
        cmd += ['--ro-bind', str(path), str(path)]
    cmd += ['--chdir', str(ROOT), '--', sys.executable, '-B', '-m', 'research.fresh', 'worker']
    child = subprocess.run(cmd, input=json.dumps([*bundle, year, name]), text=True, stdout=subprocess.PIPE, check=True)
    result = json.loads(child.stdout)
    if result.pop('identity') != identity():
        raise ValueError('The fit ran different code')
    return result


def lock(folder, hashes, token, origins=CONFIRM):
    """Seal every forecast. An interrupted run resumes at the first unsealed one."""
    if (folder / 'scoring.json').exists():
        raise ValueError('Scoring already started')
    seals = {}
    for name in VERSIONS:
        for year in origins:
            path = folder / f'{year}-{name}.json'
            seal = path.with_suffix('.lock')
            if not seal.exists():
                path.unlink(missing_ok=True)
                result = isolated_fit(folder, hashes, year, name)
                write(path, result)
                write(seal, [token, digest(path)])
                print('Locked', year, name, result.get('failed', ''), flush=True)
            if json.loads(seal.read_text()) != [token, digest(path)]:
                raise ValueError('Invalid forecast lock')
            seals[path.name] = digest(path)
    if not (folder / 'locked.json').exists():
        write(folder / 'locked.json', dict(prepared=token, forecasts=seals))
    if json.loads((folder / 'locked.json').read_text()) != dict(prepared=token, forecasts=seals):
        raise ValueError('Forecasts differ from the locked set')
    return digest(folder / 'locked.json')


def score(folder, hashes, locked, origins=CONFIRM):
    """Read outcomes once, after checking the published digest of every forecast."""
    if (folder / 'results.json').exists():
        raise ValueError('Already scored')
    seals = read(folder / 'locked.json', locked)['forecasts']
    forecasts = {(y, v): read(folder / f'{y}-{v}.json', seals[f'{y}-{v}.json']) for y in origins for v in VERSIONS}
    schedules = {y: read(folder / f'{y}-fixtures.json', hashes[f'{y}-fixtures.json']) for y in origins}
    if any(r['keys'] != schedules[y] or len(r.get('p', r['keys'])) != len(r['keys']) for (y, _), r in forecasts.items()):
        raise ValueError('Unaligned forecast')
    check_coverage(schedules, origins)
    failed = {v: r['failed'] for (_, v), r in forecasts.items() if 'failed' in r}
    if not (folder / 'scoring.json').exists():
        write(folder / 'scoring.json', locked)
    if json.loads((folder / 'scoring.json').read_text()) != locked:
        raise ValueError('Scoring began with other forecasts')
    if {'base', 'curve'} & failed.keys():
        # Every candidate is measured against both, so without them there is no candidate.
        result = dict(failed=failed, candidate=None)
        write(folder / 'results.json', result)
        return result
    years, divisions, thirds, outcomes = [], [], [], []
    for year in origins:
        rows = read(folder / f'{year}-scores.json', hashes[f'{year}-scores.json'])
        if [key for key, _ in rows] != schedules[year]:
            raise ValueError('Unaligned scores')
        for (_, div, home, away), outcome in rows:
            years.append(year)
            divisions.append(div)
            thirds.append([forecasts[year, 'base']['third'][c] for c in (home, away)])
            outcomes.append(outcome)
    countries = [COUNTRY[d[0]] for d in divisions]
    p = {v: np.concatenate([forecasts[y, v]['p'] for y in origins]) for v in VERSIONS if v not in failed}
    result = evaluate(p, outcomes, thirds, years, divisions, countries)
    ix = np.arange(len(years))
    losses = {name: -np.log(v[ix, outcomes]) for name, v in p.items()}
    groups = {'all': ix >= 0, 'shot divisions': np.isin(divisions, SHOT_DIVISIONS), 'others': ~np.isin(divisions, SHOT_DIVISIONS),
              **{str(y): np.array(years) == y for y in origins}}
    result['failed'] = failed
    result['descriptive'] = {k: dict(matches=int(m.sum()), log_loss={name: float(v[m].mean()) for name, v in losses.items()},
                                     draws={name: float(v[m, 1].mean() - (np.array(outcomes)[m] == 1).mean()) for name, v in p.items()})
                             for k, m in groups.items()}
    write(folder / 'results.json', result)
    return result


def rehearsal(folder):
    """The same prepare, lock and score steps on development seasons, compared with the exploratory forecasts."""
    token = prepare(folder, DEV, manifest(max(DEV)))
    hashes = read(folder / 'prepared.json', token)['files']
    locked = lock(folder, hashes, token, DEV)
    for name, version in VERSIONS.items():
        old = OLD / 'dev' / version
        seals = json.loads((old / 'lock.json').read_text())
        for year in DEV:
            result = json.loads((folder / f'{year}-{name}.json').read_text())
            before = read(old / f'{year}.json', seals[f'{year}.json'])
            archive = old / f'{year}.npz'
            if digest(archive) != seals[archive.name]:
                raise ValueError('Changed saved development forecasts')
            change = float(abs(np.load(archive)['p'] - result['p']).max())
            print(year, name, 'largest probability change', change, flush=True)
            if not change <= TOLERANCE or any(result[k] != before[k] for k in ('third', 'keys')):
                raise ValueError('Rehearsal differs from the exploratory fit')
    result = score(folder, hashes, locked, DEV)
    if result['candidate'] != 'clue' or any(result['versions'][v]['robust'] != (v == 'clue') for v in VERSIONS if v != 'base'):
        raise ValueError('Rehearsal decision changed')
    write(folder / 'verified.json', dict(prepared=token, results=digest(folder / 'results.json')))


def published(token):
    """A digest counts as published once the experiment record on GitHub contains it."""
    subprocess.run(['git', 'fetch', '--quiet', 'origin', 'main'], cwd=ROOT, check=True)
    text = subprocess.run(['git', 'show', 'origin/main:EXPERIMENTS.md'], cwd=ROOT, text=True, stdout=subprocess.PIPE, check=True).stdout
    if not token or token not in text:
        raise ValueError('Publish this digest in EXPERIMENTS.md first')


def coverage(folder):
    for year in DEV:
        rows = json.loads((folder / f'{year}-train.json').read_text())
        total = Counter(k[1] for _, k, _, _ in rows)
        known = Counter(k[1] for _, k, _, s in rows if s is not None)
        print(year, len(rows), sum(known.values()), ' '.join(f'{d}:{known[d]}/{total[d]}' for d in TIERS))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['dev', 'rehearse', 'freeze', 'prepare', 'lock', 'score', 'worker'])
    parser.add_argument('token', nargs='?', help='SHA-256 printed by the step before')
    args = parser.parse_args()
    dev, folder = RUN / 'rehearsal', RUN / 'confirm'
    if args.step == 'worker':
        if LOCAL.exists():
            raise ValueError('Private files visible to the fit')
        print(json.dumps(dict(predict(*json.load(sys.stdin)), identity=identity()), allow_nan=False))
    elif args.step == 'dev':
        dev = RUN / 'development'
        prepare(dev, DEV, manifest(max(DEV)))
        coverage(dev)
    elif args.step == 'rehearse':
        rehearsal(dev)
    elif args.step == 'freeze':
        proof = json.loads((dev / 'verified.json').read_text())
        rehearsal_inputs = read(dev / 'prepared.json', proof['prepared'])
        if rehearsal_inputs['frozen'] != manifest(max(DEV)) or read(dev / 'results.json', proof['results'])['candidate'] != 'clue':
            raise ValueError('Rehearsal required')
        # Hashes the confirmation files without parsing them.
        folder.mkdir(parents=True, exist_ok=True)
        write(folder / 'frozen.json', manifest(max(CONFIRM)))
        print(digest(folder / 'frozen.json'))
    elif args.step == 'prepare':
        frozen = read(folder / 'frozen.json', args.token)
        published(args.token)
        if frozen['identity'] != identity():
            raise ValueError('Changed code or environment')
        print(prepare(folder, CONFIRM, frozen))
    else:
        token = args.token if args.step == 'lock' else read(folder / 'locked.json', args.token)['prepared']
        prepared = read(folder / 'prepared.json', token)
        if prepared['frozen']['identity'] != identity() or prepared['frozen'] != json.loads((folder / 'frozen.json').read_text()):
            raise ValueError('Changed environment or freeze')
        if args.step == 'lock':
            print(lock(folder, prepared['files'], token))
        else:
            published(args.token)
            print(json.dumps(score(folder, prepared['files'], args.token), indent=2))


if __name__ == '__main__':
    main()
