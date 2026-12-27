"""Separate preparation, fitting and scoring for the 13-division experiment."""

import argparse
import csv
import io
import json
import os
import platform
import subprocess
import sys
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
SOURCES = ('model/inputs.py', 'model/strength.py', 'research/domestic.py', 'research/decision.py',
           'research/fresh.py', 'requirements-nuts.txt')


def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False)


def read(path, expected):
    if digest(path) != expected:
        raise ValueError(f'Changed file: {path.name}')
    return json.loads(path.read_text())


def identity():
    return dict(versions=VERSIONS, code={file: digest(ROOT / file) for file in SOURCES},
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                threads=os.environ.get('OPENBLAS_NUM_THREADS'), architecture=platform.machine())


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


def prepare(folder, years, frozen):
    """The only process that opens raw CSVs. No matches or numerical observations are printed."""
    folder.mkdir(parents=True, exist_ok=True)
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
    hashes = {}
    for year in years:
        train = [(s, *r) for s in range(year - 4, year) for r in history[s]]
        targets = [(key, 1 - int(np.sign(g))) for key, g, _ in history[year]
                   if key[1] in FRESH and (key[1] != 'EC' or year >= 2007)]
        for kind, content in [('train', train), ('fixtures', [key for key, _ in targets]), ('scores', targets)]:
            path = folder / f'{year}-{kind}.json'
            write(path, content)
            hashes[path.name] = digest(path)
    write(folder / 'prepared.json', dict(frozen=frozen, files=hashes))
    return digest(folder / 'prepared.json')


def predict(rows, keys, year, name):
    train = [(fixture(s, k), g, shots) for s, k, g, shots in rows]
    if {f.season for f, _, _ in train} != set(range(year - 4, year)):
        raise ValueError('Wrong training window')
    targets = [fixture(year, k) for k in keys]
    p, thirds, hyper, gradient = forecast(train, targets, TIERS, year, name)
    return dict(keys=keys, third=thirds, p=p.tolist(), hyper=hyper.tolist(), gradient=gradient)


def isolated_fit(folder, hashes, year, name):
    # Each child receives exactly one training window and one fixture list over stdin.
    bundle = []
    for kind in ('train', 'fixtures'):
        path = folder / f'{year}-{kind}.json'
        bundle.append(read(path, hashes[path.name]))
    cmd = ['bwrap', '--ro-bind', '/', '/', '--dev', '/dev', '--proc', '/proc', '--unshare-net',
           '--tmpfs', str(LOCAL), '--', sys.executable, '-B', '-m', 'research.fresh', 'worker']
    child = subprocess.run(cmd, cwd=ROOT, input=json.dumps([*bundle, year, name]), text=True,
                           stdout=subprocess.PIPE, check=True)
    return json.loads(child.stdout)


def rehearsal(folder):
    frozen = manifest(max(DEV))
    token = prepare(folder, DEV, frozen)
    prepared = read(folder / 'prepared.json', token)
    for name, version in VERSIONS.items():
        old = OLD / 'dev' / version
        lock = json.loads((old / 'lock.json').read_text())
        for year in DEV:
            path = folder / f'{year}-{name}.json'
            result = isolated_fit(folder, prepared['files'], year, name)
            write(path, result)
            write(path.with_suffix('.lock'), [token, digest(path)])
            baseline = read(old / f'{year}.json', lock[f'{year}.json'])
            archive = old / f'{year}.npz'
            if digest(archive) != lock[archive.name]:
                raise ValueError('Changed saved development forecasts')
            change = abs(np.load(archive)['p'] - result['p']).max()
            print(year, name, 'max probability change', float(change), flush=True)
            if not change <= 1e-6 or any(result[k] != baseline[k] for k in ('third', 'keys')):
                raise ValueError('Rehearsal differs from the exploratory fit')
    result = score(folder, prepared['files'], token, DEV)
    if result['candidate'] != 'clue' or any(result['versions'][v]['robust'] != (v == 'clue') for v in VERSIONS if v != 'base'):
        raise ValueError('Rehearsal decision changed')
    write(folder / 'verified.json', dict(prepared=token, results=digest(folder / 'results.json')))


def lock(folder, hashes, token):
    if (folder / 'scoring.json').exists():
        raise ValueError('Scoring already started')
    for year in CONFIRM:
        for name in VERSIONS:
            path = folder / f'{year}-{name}.json'
            seal = path.with_suffix('.lock')
            if seal.exists():
                if json.loads(seal.read_text()) != [token, digest(path)]:
                    raise ValueError('Invalid forecast lock')
                continue
            path.with_suffix('.started').touch(exist_ok=False)
            write(path, isolated_fit(folder, hashes, year, name))
            write(seal, [token, digest(path)])
            print('Locked', year, name, flush=True)


def score(folder, hashes, token, origins=CONFIRM):
    p = {v: [] for v in VERSIONS}
    years, divisions, thirds, outcomes, schedules = [], [], [], [], {}
    for year in origins:
        schedules[year] = read(folder / f'{year}-fixtures.json', hashes[f'{year}-fixtures.json'])
        for name in VERSIONS:
            path = folder / f'{year}-{name}.json'
            origin, checksum = json.loads(path.with_suffix('.lock').read_text())
            result = read(path, checksum)
            if origin != token or result['keys'] != schedules[year] or len(result['p']) != len(result['keys']):
                raise ValueError('Unaligned forecast')
            p[name].extend(result['p'])
            if name == 'base':
                for _, div, home, away in result['keys']:
                    years.append(year)
                    divisions.append(div)
                    thirds.append([result['third'][home], result['third'][away]])
    countries = [COUNTRY[d[0]] for d in divisions]
    expected = (16040, 8, 49) if origins == DEV else (18402, 8, 52)
    if (len(years), len(set(countries)), len(set(zip(years, divisions)))) != expected:
        raise ValueError('Unexpected confirmation coverage')
    write(folder / 'scoring.json', token)
    for year in origins:
        rows = read(folder / f'{year}-scores.json', hashes[f'{year}-scores.json'])
        if [key for key, _ in rows] != schedules[year]:
            raise ValueError('Unaligned scores')
        outcomes.extend(y for _, y in rows)
    p = {name: np.array(rows) for name, rows in p.items()}
    result = evaluate(p, outcomes, thirds, years, divisions, countries)
    ix = np.arange(len(years))
    losses = {name: -np.log(v[ix, outcomes]) for name, v in p.items()}
    covered = np.isin(divisions, ['E2', 'E3', 'EC', 'SC0'])
    result['descriptive'] = {k: dict(matches=int(m.sum()), log_loss={name: float(v[m].mean()) for name, v in losses.items()})
                             for k, m in [('all', ix >= 0), ('shot divisions', covered), ('others', ~covered)]}
    write(folder / 'results.json', result)
    return result


def coverage(folder):
    for year in DEV:
        rows = json.loads((folder / f'{year}-train.json').read_text())
        total = Counter(k[1] for _, k, _, _ in rows)
        known = Counter(k[1] for _, k, _, s in rows if s is not None)
        print(year, len(rows), sum(known.values()), ' '.join(f'{d}:{known[d]}/{total[d]}' for d in TIERS))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['dev', 'rehearse', 'freeze', 'prepare', 'lock', 'score', 'worker'])
    parser.add_argument('token', nargs='?', help='SHA-256 printed by freeze or prepare')
    args = parser.parse_args()
    dev, folder = RUN / 'rehearsal', RUN / 'confirm'
    if args.step == 'worker':
        if not LOCAL.is_dir() or any(LOCAL.iterdir()):
            raise ValueError('Private files visible to fit')
        print(json.dumps(predict(*json.load(sys.stdin)), allow_nan=False))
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
        folder.mkdir(parents=True)
        write(folder / 'frozen.json', manifest(max(CONFIRM)))
        print(digest(folder / 'frozen.json'))
    elif args.step == 'prepare':
        frozen = read(folder / 'frozen.json', args.token)
        if frozen['identity'] != identity() or not (OLD / 'CONFIRM-UNLOCKED').exists():
            raise ValueError('Changed environment or confirmation still locked')
        print(prepare(folder, CONFIRM, frozen))
    else:
        prepared = read(folder / 'prepared.json', args.token)
        if prepared['frozen']['identity'] != identity() or prepared['frozen'] != json.loads((folder / 'frozen.json').read_text()):
            raise ValueError('Changed environment or freeze')
        if args.step == 'lock':
            lock(folder, prepared['files'], args.token)
        else:
            print(json.dumps(score(folder, prepared['files'], args.token), indent=2))


if __name__ == '__main__':
    main()
