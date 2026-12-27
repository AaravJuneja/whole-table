"""One-time weekly confirmation on 13 divisions. EXPERIMENTS.md holds the rule and the published digests."""

import argparse
import csv
import fcntl
import io
import json
import os
import platform
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from functools import cache
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import scipy
from scipy.stats import t as student

from model.inputs import Fixture, digest
from research.decision import scenarios
from research.domestic import VERSIONS, Domestic, forecast
from research.elo import elo
from research.fresh import ALIAS as KNOWN, COUNTRY, FRESH, LOCAL, RAW, ROOT, SOURCES, TIERS, published, read, write
from research.weekly import probabilities


RUN = LOCAL / 'weekly-confirmation'
SCORED = (*range(2012, 2019), *range(2022, 2026))
REHEARSED = tuple(range(2008, 2012))
NEW = RAW / 'weekly-confirmation'
BELOW = ('E2', 'D2', 'I2', 'F2')
ALIAS = {**KNOWN, 'Telford United': 'AFC Telford United', 'FC Edinburgh': 'Edinburgh City', 'Mouscron-Peruwelz': 'Mouscron',
         'OFI Crete': 'OFI', 'Osmanlispor': 'Ankaraspor'}
OPPONENTS = ('base', 'july', 'elo')
MINIMUM = .0005
TOLERANCE = dict(weak=2., middle=2., strong=2., draws=1.5)
CODE = (*SOURCES, 'research/weekly.py', 'research/elo.py', 'research/elo.json', 'research/confirm.py')


@cache  # one run keeps the code it started with, and every fit must match it
def identity():
    if not os.environ.get('OPENBLAS_NUM_THREADS'):
        raise ValueError('Set OPENBLAS_NUM_THREADS')
    return dict(code={file: digest(ROOT / file) for file in CODE}, python=platform.python_version(), numpy=np.__version__,
                scipy=scipy.__version__, threads=os.environ['OPENBLAS_NUM_THREADS'], architecture=platform.machine())


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def raw_files(scored):
    """Four seasons before the first scored one, then everything to the last."""
    for year in range(scored[0] - 4, scored[-1] + 1):
        for div in FRESH:
            if div != 'EC' or year >= 2005:
                name = f'{div}-{year % 100:02d}{(year + 1) % 100:02d}.csv'
                yield year, div, (RAW / '2026-12-27-fresh' if year < 2012 else NEW) / name


def records(data, div, name):
    """Rows of one division's file. Errors name the place and never the value, because it could be a score."""
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = data.decode('latin-1')
    reader = csv.DictReader(io.StringIO(text))
    needed = ['Div'], ['Date'], ['HomeTeam', 'HT'], ['AwayTeam', 'AT'], ['FTHG', 'HG'], ['FTAG', 'AG']
    for names in needed:
        if not set(names) & set(reader.fieldnames or ()):
            raise ValueError(f'{name} has no {names[0]} column')
    # Some files end with a stray betting value on an otherwise empty row.
    rows = [(i, row) for i, row in enumerate(reader, 2) if any((row.get(n) or '').strip() for names in needed for n in names)]
    if not rows or any((row['Div'] or '').strip() != div for _, row in rows):
        raise ValueError(f'{name} is empty or holds another division')
    return rows


def download():
    """Fetch each new file once by its own address. Season zips also hold the sealed divisions."""
    published(fingerprint(identity()['code']))
    NEW.mkdir(exist_ok=True)
    odd = []
    for _, div, path in raw_files(SCORED):
        if path.parent != NEW:
            continue
        if path.exists():
            records(path.read_bytes(), div, path.name)
            continue
        request = Request(f'https://www.football-data.co.uk/mmz4281/{path.stem[-4:]}/{div}.csv',
                          headers={'User-Agent': 'WholeTableResearch/1.0 (https://github.com/AaravJuneja/whole-table)'})
        with urlopen(request, timeout=40) as response:
            data = response.read()
        time.sleep(1.2)
        try:
            records(data, div, path.name)
        except ValueError as error:
            odd.append(str(error))
            continue
        partial = path.with_suffix('.part')
        partial.write_bytes(data)
        partial.rename(path)
    print(len(list(NEW.glob('*.csv'))), 'files')
    if odd:
        raise ValueError('Not saved: ' + '; '.join(odd))


def fixture(year, key):
    day, div, home, away = key
    return Fixture(year, date.fromisoformat(day), div, 'Regular', home, away, div, div, 'nominal', 'main')


def parse(path, year, div, aliases=ALIAS):
    """Matches as [day, division, home, away], capped home margin, log shot ratio. Also counts dropped rows."""
    last = date(year + 1, 8, 31) if year == 2019 else date(year + 1, 6, 30)
    rows, dropped = [], 0
    for line, row in records(path.read_bytes(), div, path.name):
        cell = lambda *names: next((v for n in names if (v := (row.get(n) or '').strip())), '')
        home, away, goals = cell('HomeTeam', 'HT'), cell('AwayTeam', 'AT'), [cell('FTHG', 'HG'), cell('FTAG', 'AG')]
        if not home and not away and not any(goals):
            continue
        if not home or not away or not all(goals):
            dropped += 1
            continue
        day = cell('Date')
        shots = [cell('HS'), cell('AS')]
        try:
            day = datetime.strptime(day, '%d/%m/%Y' if len(day.split('/')[-1]) == 4 else '%d/%m/%y').date()
            goals, shots = [int(g) for g in goals], [float(s) for s in shots] if all(shots) else None
        except ValueError:
            raise ValueError(f'Unreadable date, goals or shots in {path.name}, row {line}') from None
        if home == away or min(goals) < 0 or not date(year, 7, 1) <= day <= last:
            raise ValueError(f'Invalid match in {path.name}, row {line}')
        ratio = None
        if shots:
            if min(shots) < 0 or not all(s.is_integer() for s in shots):
                raise ValueError(f'Invalid shots in {path.name}, row {line}')
            if sum(shots):
                ratio = float(np.log((shots[0] + .5) / (shots[1] + .5)))
        clubs = [f'{COUNTRY[div[0]]}:{aliases.get(c, c)}' for c in (home, away)]
        rows.append(([day.isoformat(), div, *clubs], max(-3, min(3, goals[0] - goals[1])), ratio))
    first = {}
    for (day, _, *clubs), _, _ in rows:
        for c in clubs:
            first[c] = min(first.get(c, day), day)
    late = {c for c, day in first.items() if day > date(year, 12, 31).isoformat()}
    kept = [r for r in rows if not late & set(r[0][2:])]
    return kept, dict(incomplete=dropped, late_club=len(rows) - len(kept))


def load(scored, aliases=ALIAS):
    """All matches by season, and what each file held."""
    seasons, counts, keys, membership, ends = defaultdict(list), {}, set(), {}, {}
    for year, div, path in raw_files(scored):
        rows, dropped = parse(path, year, div, aliases)
        if not rows:
            raise ValueError(f'No matches in {path.name}')
        counts[path.name] = dict(matches=len(rows), **dropped)
        first, last = min(r[0][0] for r in rows), max(r[0][0] for r in rows)
        # Elo replays whole seasons in turn, so two seasons of one country must not overlap.
        if first <= ends.get((year - 1, COUNTRY[div[0]]), ''):
            raise ValueError(f'{path.name} starts before the last season ended')
        ends[year, COUNTRY[div[0]]] = max(last, ends.get((year, COUNTRY[div[0]]), ''))
        for row in rows:
            pair = year, div, *row[0][2:], row[0][0]
            if pair in keys or any(membership.setdefault((year, c), div) != div for c in row[0][2:]):
                raise ValueError(f'Repeated match or club in two divisions: {path.name}')
            keys.add(pair)
        seasons[year].extend(rows)
    for rows in seasons.values():
        rows.sort(key=lambda r: r[0])
    return dict(seasons), counts


def audit(scored):
    """Structure and club names only. No score, shot count or anything derived from them is printed."""
    seasons, counts = load(scored)
    names, where = defaultdict(set), defaultdict(set)
    for year, rows in seasons.items():
        for div in FRESH:
            part = [r for r in rows if r[0][1] == div]
            if part:
                clubs = {c for r in part for c in r[0][2:]}
                for c in clubs:
                    names[c].add(year)
                    where[c].add(div)
                gone = {k: v for k, v in counts[f'{div}-{year % 100:02d}{(year + 1) % 100:02d}.csv'].items() if k != 'matches'}
                gone['fewer than home and away'] = len(part) < len(clubs) * (len(clubs) - 1)
                print(year, div, len(part), 'matches', len(clubs), 'clubs', sum(r[2] is not None for r in part), 'with shots',
                      min(r[0][0] for r in part), max(r[0][0] for r in part), *(f'{k} {v}' for k, v in gone.items() if v))
    for c in sorted(names):
        years = sorted(names[c])
        print(c, ','.join(sorted(where[c])), ' '.join(str(y) for y in years))


def rosters(rows):
    clubs = defaultdict(set)
    for (_, div, *pair), _, _ in rows:
        clubs[div].update(pair)
    return {div: sorted(c) for div, c in sorted(clubs.items())}


def eligible(year, rows):
    return [r for r in rows if r[0][1] != 'EC' or year >= 2007]


def job(seasons, year, version, update=None):
    """Everything one forecast may see: earlier seasons, results before the update day, and fixtures without results."""
    rows = seasons[year]
    targets = eligible(year, rows)
    start = date(year, 7, 1)
    if update is None:
        seen, wanted = [], targets
    else:
        day = (start + timedelta(7 * update)).isoformat()
        end = (start + timedelta(7 * update + 7)).isoformat()
        seen, wanted = [r for r in rows if r[0][0] < day], [r for r in targets if day <= r[0][0] < end]
    return dict(year=year, version=version, history=[[y, *r] for y in range(year - 4, year) for r in seasons.get(y, [])],
                seen=seen, fixtures=[r[0] for r in wanted], rosters=rosters(rows))


def work(kind, year, version, history, seen, fixtures, rosters, settings=None):
    """Runs inside the sandbox."""
    train = [(fixture(y, k), g, s) for y, k, g, s in history]
    targets = [fixture(year, k) for k in fixtures]
    if any(f.season >= year or f.day >= date(year, 7, 1) for f, _, _ in train):
        raise ValueError('History overlaps the season')
    try:
        if kind == 'settings':
            return dict(settings=forecast(train, targets, TIERS, year, version)[2].tolist())
        now = [(fixture(year, k), g, s) for k, g, s in seen]
        if any(f.day >= min(t.day for t in targets) for f, _, _ in now):
            raise ValueError('Result from the forecast week')
        membership = {(year, c): d for d, clubs in rosters.items() for c in clubs}
        membership.update(((f.season, c), f.competition) for f, _, _ in train for c in (f.home, f.away))
        net = Domestic([*train, *now], targets, membership, year, TIERS, version)
        p = probabilities(net, (np.array(settings) - net.location) / net.width)
        if not np.isfinite(p).all() or not (p > 0).all():
            raise ArithmeticError('Invalid probabilities')
        return dict(p=p.tolist())
    except (ArithmeticError, np.linalg.LinAlgError, RuntimeError) as error:
        return dict(failed=str(error))


def sandbox(**task):
    """Fit in a child process with no network and no files except the code and Python."""
    visible = ['/usr', sys.base_prefix, Path.home() / '.cache' / 'uv', ROOT / 'model', ROOT / 'research', ROOT / 'requirements-nuts.txt']
    command = ['bwrap', '--unshare-all', '--die-with-parent', '--clearenv', '--setenv', 'OPENBLAS_NUM_THREADS',
               os.environ['OPENBLAS_NUM_THREADS'], '--dev', '/dev', '--proc', '/proc', '--symlink', 'usr/lib64', '/lib64',
               '--symlink', 'usr/lib', '/lib']
    for path in visible:
        command += ['--ro-bind', str(path), str(path)]
    command += ['--chdir', str(ROOT), '--', sys.executable, '-B', '-m', 'research.confirm', 'worker']
    result = json.loads(subprocess.run(command, input=json.dumps(task), text=True, stdout=subprocess.PIPE, check=True).stdout)
    if result.pop('identity') != identity():
        raise ValueError('The fit ran different code')
    return result


def seal(path, token, make):
    """Write a result once. A second run reuses it, including a recorded failure."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        result = make()
        write(path, dict(token=token, sha=fingerprint(result), **result))
    result = json.loads(path.read_text())
    if result.pop('token') != token or result.pop('sha') != fingerprint(result):
        raise ValueError(f'{path.name} changed or belongs to another run')
    return result


def prepare(folder, scored, frozen, aliases=ALIAS):
    if (folder / 'prepared.json').exists():
        raise ValueError('Already prepared')
    if {p.name: digest(p) for *_, p in raw_files(scored)} != frozen['raw']:
        raise ValueError('Source changed')
    seasons, counts = load(scored, aliases)
    if counts != frozen['counts']:
        raise ValueError('Match counts differ from the audit')
    folder.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for year, rows in seasons.items():
        path = folder / f'{year}.json'
        path.unlink(missing_ok=True)  # left by an interrupted run
        write(path, rows)
        hashes[path.name] = digest(path)
    write(folder / 'prepared.json', dict(frozen=frozen, files=hashes))
    return digest(folder / 'prepared.json')


def seasons_of(folder, token):
    files = read(folder / 'prepared.json', token)['files']
    return {int(name[:4]): read(folder / name, sha) for name, sha in files.items()}


def lock(folder, token, scored, fit=sandbox, jobs=1):
    """Seal every forecast. An interrupted run continues with the unsealed ones."""
    if (folder / 'scoring.json').exists():
        raise ValueError('Scoring already started')
    seasons = seasons_of(folder, token)
    sealed = folder / 'forecasts'

    def settings(year, version):
        return seal(sealed / f'{year}-{version}-settings.json', token, lambda: fit(kind='settings', **job(seasons, year, version)))

    def update(year, version, week, name):
        fitted = settings(year, version)
        def make():
            if 'failed' in fitted:
                return fitted
            return fit(kind='update', settings=fitted['settings'], **job(seasons, year, version, week))
        return seal(sealed / f'{year}-{name}.json', token, make)

    with ThreadPoolExecutor(jobs) as pool:
        for done in [pool.submit(settings, y, v) for v in ('clue', 'base') for y in scored]:
            done.result()
        waiting = []
        for year in scored:
            start = date(year, 7, 1)
            weeks = sorted({(date.fromisoformat(r[0][0]) - start).days // 7 for r in eligible(year, seasons[year])})
            waiting += [pool.submit(update, year, v, w, f'{v}-{w:02d}') for v in ('clue', 'base') for w in weeks]
            waiting.append(pool.submit(update, year, 'clue', None, 'july'))
        for done in waiting:
            done.result()
    ratings = json.loads((ROOT / 'research' / 'elo.json').read_text())
    rows = [(fixture(y, k), g, s) for y in sorted(seasons) for k, g, s in seasons[y]]
    for name in ('elo', 'elo_18'):
        try:
            p = elo(rows, TIERS, ratings[name], BELOW if name == 'elo' else ())
        except ArithmeticError:
            p = np.full((len(rows), 3), np.nan)
        at = {(f.season, *f.key): i for i, (f, _, _) in enumerate(rows)}
        for year in scored:
            index = [at[year, *fixture(year, r[0]).key] for r in eligible(year, seasons[year])]
            valid = np.isfinite(p[index]).all() and (p[index] > 0).all()
            seal(sealed / f'{year}-{name}.json', token, lambda: dict(p=p[index].tolist()) if valid else dict(failed='Invalid probabilities'))
    content = dict(prepared=token, forecasts={p.name: digest(p) for p in sorted(sealed.iterdir())})
    if not (folder / 'locked.json').exists():
        write(folder / 'locked.json', content)
    if json.loads((folder / 'locked.json').read_text()) != content:
        raise ValueError('Forecasts differ from the locked set')
    return digest(folder / 'locked.json')


def sealed_forecasts(folder, locked):
    """The locked files, and the failures that stop the test. The earlier Elo decides nothing, so it can't stop it."""
    content = read(folder / 'locked.json', locked)
    saved = {name: read(folder / 'forecasts' / name, sha) for name, sha in content['forecasts'].items()}
    return content['prepared'], saved, {name: r['failed'] for name, r in saved.items() if 'failed' in r and 'elo_18' not in name}


def collect(folder, locked, scored):
    """The locked forecasts in fixture order, with the matches."""
    prepared, saved, _ = sealed_forecasts(folder, locked)
    seasons = seasons_of(folder, prepared)
    parts, rows = defaultdict(list), []
    for year in scored:
        targets = eligible(year, seasons[year])
        rows += [(year, *r) for r in targets]
        for name in ('july', 'elo', 'elo_18'):
            parts[name] += saved[f'{year}-{name}.json'].get('p', [])
        for name in ('clue', 'base'):
            parts[name] += [p for f in sorted(saved) if f.startswith(f'{year}-{name}-') and 'settings' not in f for p in saved[f]['p']]
    if len(parts['elo_18']) != len(rows):
        del parts['elo_18']  # failed, so reported as missing
    if any(len(p) != len(rows) for p in parts.values()):
        raise ValueError('Unaligned forecasts')
    return {name: np.array(p) for name, p in parts.items()}, rows


def mean_gains(delta, y, countries):
    """Match and equal-country gains for the real sample, then for every deleted match and every changed result."""
    index, outcome, removed = scenarios(y)
    value = delta[np.arange(len(y)), y]
    change = np.where(removed, 0., delta[index, outcome]) - value[index]
    _, label = np.unique(countries, return_inverse=True)
    count, total = np.bincount(label), np.bincount(label, value)
    j = label[index]
    country = ((total / count).sum() - total[j] / count[j] + (total[j] + change) / (count[j] - removed)) / len(count)
    return (value.sum() + change) / (len(y) - removed), country


def interval(values):
    """Mean of the season values with a 90% t interval. Its lower end is the one-sided 95% bound."""
    half = student.ppf(.95, len(values) - 1) * np.std(values, ddof=1) / len(values)**.5
    return float(np.mean(values)), float(np.mean(values) - half), float(np.mean(values) + half)


def clustered(values, keys):
    """Standard error of the mean when matches in one cluster move together."""
    _, label = np.unique(np.column_stack([np.asarray(k).astype(str) for k in keys]), axis=0, return_inverse=True)
    sums = np.bincount(label.ravel(), values - values.mean())
    return float((len(sums) / (len(sums) - 1) * (sums**2).sum())**.5 / len(values))


def calibration(p, y, seasons):
    share, order = p[:, 0] + .5 * p[:, 1], np.empty(len(y), int)
    order[np.argsort(share, kind='stable')] = np.arange(len(y))
    third, miss = order * 3 // len(y), 100 * (1 - y / 2 - share)
    years = np.unique(seasons)
    result = {name: interval([miss[(seasons == s) & (third == k)].mean() for s in years])
              for k, name in enumerate(('weak', 'middle', 'strong'))}
    result['draws'] = interval([100 * (p[seasons == s, 1].mean() - (y[seasons == s] == 1).mean()) for s in years])
    return result


def judge(p, y, seasons, countries):
    y, seasons, countries = map(np.asarray, (y, seasons, countries))
    for name, q in p.items():
        if q.shape != (len(y), 3) or not (q > 0).all() or not np.allclose(q.sum(1), 1, atol=1e-10, rtol=0):
            raise ValueError(f'Invalid forecast: {name}')
    logs, years, checks, against = {k: np.log(q) for k, q in p.items()}, np.unique(seasons), {}, {}
    for name in p:
        if name == 'clue':
            continue
        delta = logs['clue'] - logs[name]
        value = delta[np.arange(len(y)), y]
        gain, country = mean_gains(delta, y, countries)
        without = {str(s): float(value[seasons != s].mean()) for s in years}
        mean, low, _ = interval([value[seasons == s].mean() for s in years])
        against[name] = dict(gain=float(gain[0]), country=float(country[0]), season_mean=mean, lower_bound=low,
                             by_season={str(s): float(value[seasons == s].mean()) for s in years},
                             by_country={str(c): float(value[countries == c].mean()) for c in np.unique(countries)},
                             without_season=without, worst_match_gain=float(gain.min()), worst_match_country=float(country.min()))
        if name in OPPONENTS:
            checks[name] = dict(gain=bool(gain[0] >= MINIMUM), certain=low > 0, country=bool(country[0] > 0),
                                season=min(without.values()) >= MINIMUM, match=bool((gain >= MINIMUM).all() and (country > 0).all()))
    accuracy = {name: calibration(q, y, seasons) for name, q in p.items()}
    checks['calibration'] = {k: -limit < accuracy['clue'][k][1] and accuracy['clue'][k][2] < limit for k, limit in TOLERANCE.items()}
    return dict(matches=len(y), passed=all(all(c.values()) for c in checks.values()), checks=checks, against=against,
                calibration=accuracy, log_loss={k: float(-q[np.arange(len(y)), y].mean()) for k, q in logs.items()})


def score(folder, locked, scored):
    if (folder / 'results.json').exists():
        raise ValueError('Already scored')
    failed = sealed_forecasts(folder, locked)[2]
    if failed:  # no outcome has been read, so these seasons remain unused
        return dict(failed=failed, passed=None)
    if not (folder / 'scoring.json').exists():
        write(folder / 'scoring.json', locked)
    if json.loads((folder / 'scoring.json').read_text()) != locked:
        raise ValueError('Scoring began with other forecasts')
    p, rows = collect(folder, locked, scored)
    y = [1 - int(np.sign(margin)) for _, _, margin, _ in rows]
    seasons, divisions = np.array([r[0] for r in rows]), np.array([r[1][1] for r in rows])
    countries = np.array([COUNTRY[d[0]] for d in divisions])
    result = judge(p, y, seasons, countries)
    losses = {name: -np.log(q[np.arange(len(y)), y]) for name, q in p.items()}
    for name, against in result['against'].items():
        gain = losses[name] - losses['clue']
        against['by_division'] = {str(d): float(gain[divisions == d].mean()) for d in FRESH if (divisions == d).any()}
        against['standard_error'] = {label: clustered(gain, keys) for label, keys in
                                     (('division-season', [divisions, seasons]), ('country-season', [countries, seasons]), ('season', [seasons]))}
    parts = {**{str(d): divisions == d for d in FRESH}, 'to 2016/17': seasons < 2017, 'from 2017/18': seasons >= 2017}
    result['log_loss_by_part'] = {k: dict(matches=int(m.sum()), **{n: float(v[m].mean()) for n, v in losses.items()})
                                  for k, m in parts.items() if m.any()}
    write(folder / 'results.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['rehearse', 'download', 'audit', 'freeze', 'prepare', 'lock', 'score', 'worker'])
    parser.add_argument('token', nargs='?', help='SHA-256 printed by the step before')
    parser.add_argument('--jobs', type=int, default=1)
    args = parser.parse_args()
    folder = RUN / 'test'
    if args.step == 'worker':
        if LOCAL.exists():
            raise ValueError('Private files visible to the fit')
        print(json.dumps(dict(work(**json.load(sys.stdin)), identity=identity()), allow_nan=False))
        return
    RUN.mkdir(exist_ok=True)
    gate = (RUN / 'running').open('w')
    fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)  # one step at a time
    if args.step == 'rehearse':
        folder = RUN / 'rehearsal'
        frozen = dict(identity=identity(), raw={p.name: digest(p) for *_, p in raw_files(REHEARSED)}, counts=load(REHEARSED)[1])
        token = digest(folder / 'prepared.json') if (folder / 'prepared.json').exists() else prepare(folder, REHEARSED, frozen)
        if read(folder / 'prepared.json', token)['frozen'] != frozen:
            raise ValueError('Code or files changed since this rehearsal began')
        print(json.dumps(score(folder, lock(folder, token, REHEARSED, jobs=args.jobs), REHEARSED), indent=2))
    elif args.step == 'download':
        download()
    elif args.step == 'audit':
        audit(SCORED)
    elif args.step == 'freeze':
        folder.mkdir(parents=True, exist_ok=True)
        write(folder / 'frozen.json', dict(identity=identity(), raw={p.name: digest(p) for *_, p in raw_files(SCORED)}, counts=load(SCORED)[1]))
        print(digest(folder / 'frozen.json'))
    elif args.step == 'prepare':
        frozen = read(folder / 'frozen.json', args.token)
        published(args.token)
        if frozen['identity'] != identity():
            raise ValueError('Changed code or environment')
        print(prepare(folder, SCORED, frozen))
    else:
        token = args.token if args.step == 'lock' else read(folder / 'locked.json', args.token)['prepared']
        if read(folder / 'prepared.json', token)['frozen']['identity'] != identity():
            raise ValueError('Changed code or environment')
        published(args.token)
        if args.step == 'lock':
            print(lock(folder, token, SCORED, jobs=args.jobs))
        else:
            print(json.dumps(score(folder, args.token, SCORED), indent=2))


if __name__ == '__main__':
    main()
