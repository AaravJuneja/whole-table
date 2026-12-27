"""Forecasts published before kickoff, and the one test they face. EXPERIMENTS.md holds the rule."""

import argparse
import csv
import fcntl
import io
import json
import os
import subprocess
import tempfile
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import numpy as np
from scipy.stats import t as student

from model.inputs import Fixture, digest
from research.confirm import ALIAS, records
from research.domestic import Domestic, forecast
from research.elo import elo
from research.fresh import RAW, ROOT, write
from research.weekly import probabilities


TIERS = dict(E0=1, E1=2, E2=3, E3=4, EC=5, SC0=1, SC1=2, SC2=3, SC3=4, D1=1, D2=2, SP1=1, SP2=2,
             I1=1, I2=2, F1=1, F2=2, P1=1, N1=1, B1=1, T1=1, G1=1)
NINE = ('E0', 'E1', 'SP1', 'SP2', 'D1', 'I1', 'F1', 'P1', 'N1')
COUNTRY = dict(E='ENG', EC='ENG', SC='SCO', D='GER', SP='ESP', I='ITA', F='FRA', P='POR', N='NED', B='BEL', T='TUR', G='GRE')
SITE = 'https://football-data.co.uk'
AGENT = 'WholeTableResearch/1.0 (https://github.com/AaravJuneja/whole-table)'
STORE = RAW / 'live'
BRANCH = ROOT / '.pilot-local' / 'worktrees' / 'forecasts'
REPO = 'AaravJuneja/whole-table'
LONDON = ZoneInfo('Europe/London')
NAMES = ('clue', 'base', 'elo')
CODE = ('model/inputs.py', 'model/strength.py', 'research/confirm.py', 'research/domestic.py', 'research/elo.json',
        'research/elo.py', 'research/fresh.py', 'research/live.py', 'research/weekly.py', 'requirements-nuts.txt')
FIRST = 2020  # Elo learns from here on, the weekly models from the four seasons before
NOTICE = timedelta(minutes=20)
SIGNED = timedelta(minutes=10)
MOVED = 7
START = '2027-01-01T00:00Z'
SIZE, MINIMUM, COVERAGE = 8000, .0005, .9
LIMITS = dict(weak=2., middle=2., strong=2., draws=1.5)


def country(div):
    return COUNTRY[div.rstrip('0123456789')]


def club(div, name):
    return f'{country(div)}:{ALIAS.get(name, name)}'


def played_on(text):
    return datetime.strptime(text, '%d/%m/%Y' if len(text.split('/')[-1]) == 4 else '%d/%m/%y').date()


def kickoff(day, clock):
    """The source lists UK time. A missing time counts as the start of the day."""
    hour, minute = map(int, (clock or '00:00').split(':'))
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=LONDON).astimezone(timezone.utc)


def stamp(moment):
    return moment.strftime('%Y-%m-%dT%H:%MZ')


def results(data, div, year):
    """One division's finished matches as [day, division, home, away], capped home margin, log shot ratio, kickoff."""
    rows, seen = [], set()
    for line, row in records(data, div, f'{div} {year}'):
        cell = lambda name: (row.get(name) or '').strip()
        goals, shots = [cell('FTHG'), cell('FTAG')], [cell('HS'), cell('AS')]
        if not cell('HomeTeam') or not cell('AwayTeam') or not all(goals):
            continue
        try:
            day = played_on(cell('Date'))
            goals, shots = [int(g) for g in goals], [int(s) for s in shots] if all(shots) else None
        except ValueError:
            raise ValueError(f'Unreadable date, goals or shots in {div} {year}, row {line}') from None
        home, away = club(div, cell('HomeTeam')), club(div, cell('AwayTeam'))
        if home == away or min(goals) < 0 or not date(year, 7, 1) <= day < date(year + 1, 7, 1) or (day, home) in seen:
            raise ValueError(f'Invalid match in {div} {year}, row {line}')
        seen.add((day, home))
        ratio = float(np.log((shots[0] + .5) / (shots[1] + .5))) if shots and sum(shots) else None
        rows.append(([day.isoformat(), div, home, away], max(-3, min(3, goals[0] - goals[1])), ratio, stamp(kickoff(day, cell('Time')))))
    return rows


def fixtures(data):
    """Listed matches in our divisions, without anything but the clubs and the time."""
    listed = {}
    for row in csv.DictReader(io.StringIO(data.decode('utf-8-sig'))):
        div = (row['Div'] or '').strip()
        if div in TIERS and row['HomeTeam'].strip() and row['AwayTeam'].strip():
            day, clock = played_on(row['Date'].strip()), (row['Time'] or '').strip()
            match = dict(division=div, home=club(div, row['HomeTeam'].strip()), away=club(div, row['AwayTeam'].strip()),
                         date=day.isoformat(), kickoff=stamp(kickoff(day, clock)))
            if listed.setdefault((div, match['home'], match['away'], match['date']), match) != match:
                raise ValueError(f'Conflicting fixture: {match}')
    return sorted(listed.values(), key=lambda m: (m['kickoff'], m['division'], m['home']))


def season(day):
    return day.year if day.month >= 7 else day.year - 1


def covers(forecast, home, away, day):
    """Whether a forecast belongs to a match: the same clubs, within seven days of the date it was listed for."""
    return (forecast['home'], forecast['away']) == (home, away) and abs((date.fromisoformat(forecast['date']) - day).days) <= MOVED


def wanted(listed, batches, now):
    """Matches that still need a forecast and leave enough time to sign it."""
    done = defaultdict(list)
    for batch in batches:
        for m in batch['matches']:
            done[m['division']].append(m)
    return [m for m in listed if m['kickoff'] >= stamp(now + NOTICE)
            and not any(covers(old, m['home'], m['away'], date.fromisoformat(m['date'])) for old in done[m['division']])]


def fixture(year, key):
    day, div, home, away = key
    return Fixture(year, date.fromisoformat(day), div, 'Regular', home, away, div, div, 'nominal', 'main')


def key(match):
    return [match[k] for k in ('date', 'division', 'home', 'away')]


def rows_of(year, matches):
    return [(fixture(year, k), g, s) for k, g, s, _ in matches]


def settle(history, year, rosters):
    """Settings for both weekly models, from the four seasons before."""
    train = [r for y in range(year - 4, year) for r in rows_of(y, history[y])]
    # The fit reads the club lists and never a result, so any pairing of the clubs will do.
    pairs = [fixture(year, [f'{year}-08-01', div, a, b]) for div, clubs in rosters.items()
             for a, b in zip(clubs, clubs[1:] + clubs[:1], strict=True)]
    return {v: forecast(train, pairs, TIERS, year, v)[2].tolist() for v in ('clue', 'base')}


def predict(history, year, current, targets, rosters, settings, ratings):
    """All three forecasts for each target. Weekly models use results from before the match's week, Elo from before its day."""
    for m in targets:
        if not {m['home'], m['away']} <= set(rosters[m['division']]):
            raise ValueError(f'Unknown club: {m}')
    start, groups, days = date(year, 7, 1), defaultdict(list), defaultdict(list)
    for i, m in enumerate(targets):
        day = date.fromisoformat(m['date'])
        groups[(day - start).days // 7].append(i)
        days[day].append(i)
    p = {name: np.empty((len(targets), 3)) for name in NAMES}
    train = [r for y in range(year - 4, year) for r in rows_of(y, history[y])]
    membership = {(f.season, c): f.competition for f, _, _ in train for c in (f.home, f.away)}
    membership.update({(year, c): div for div, clubs in rosters.items() for c in clubs})
    now = rows_of(year, current)
    for week, index in groups.items():
        cut = start + timedelta(7 * week)
        seen = [*train, *(r for r in now if r[0].day < cut)]
        for version in ('clue', 'base'):
            net = Domestic(seen, [fixture(year, key(targets[i])) for i in index], membership, year, TIERS, version)
            p[version][index] = probabilities(net, (np.array(settings[version]) - net.location) / net.width)
    past = [r for y in sorted(history) for r in rows_of(y, history[y])]
    for day, index in days.items():
        # Targets go in last and one day at a time, so their placeholder margin can't move a rating anyone uses.
        rows = [*past, *(r for r in now if r[0].day < day), *((fixture(year, key(targets[i])), 0, None) for i in index)]
        p['elo'][index] = elo(rows, TIERS, ratings, clubs={year: rosters})[-len(index):]
    for name in NAMES:
        if not np.isfinite(p[name]).all() or not (p[name] > 0).all() or not np.allclose(p[name].sum(1), 1):
            raise ArithmeticError(f'Invalid {name} forecast')
    return {name: np.round(p[name], 8).tolist() for name in NAMES}


def identity():
    return {file: digest(ROOT / file) for file in CODE}


def text(value):
    return json.dumps(value, indent=1, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n'


def load_batches(folder):
    """Every published batch, checked to be a complete chain."""
    batches, previous = [], None
    for number, path in enumerate(sorted((folder / 'batches').glob('*.json')), 1):
        batch = json.loads(path.read_text())
        if path.name != f'{number:04d}.json' or batch['number'] != number or batch['previous'] != previous:
            raise ValueError(f'Broken chain at {path.name}')
        batches.append(batch)
        previous = digest(path)
    return batches, previous


def download(name, tag=None):
    headers = {'User-Agent': AGENT} | ({'If-None-Match': tag} if tag else {})
    try:
        with urlopen(Request(f'{SITE}/{name}', headers=headers), timeout=60) as response:
            body = response.read()
            if len(body) != int(response.headers.get('Content-Length', len(body))):
                raise ValueError(f'Incomplete file: {name}')
            return body, response.headers['ETag'], response.headers['Date']
    except HTTPError as error:
        if error.code == 304:
            return None, tag, error.headers['Date']
        raise


def keep(body):
    """Save a private source file under its hash."""
    name = sha256(body).hexdigest()
    path = STORE / f'{name}.csv'
    if not path.exists():
        part = path.with_suffix('.part')
        part.write_bytes(body)
        part.rename(path)
    return name


def past_file(year, div):
    folder = RAW / '2026-12-25' if div in NINE else RAW / 'weekly-confirmation'
    return folder / f'{div}-{year % 100:02d}{(year + 1) % 100:02d}.csv'


def past(years, path=past_file):
    return {y: [r for div in TIERS for r in results(path(y, div).read_bytes(), div, y)] for y in years}


def rosters_of(rows):
    clubs = defaultdict(set)
    for (_, div, *pair), *_ in rows:
        clubs[div].update(pair)
    return {div: sorted(names) for div, names in sorted(clubs.items())}


def git(*command):
    return subprocess.run(['git', '-C', str(BRANCH), *command], check=True, text=True, stdout=subprocess.PIPE).stdout.strip()


def publish(name, content, message):
    path = BRANCH / name
    path.parent.mkdir(exist_ok=True)
    with path.open('x') as file:
        file.write(content)
    try:
        git('add', '--', name)
        git('commit', '-q', '-m', message)
        git('push', '-q', 'origin', 'HEAD:forecasts')
    except subprocess.CalledProcessError:
        git('reset', '-q', '--hard', 'origin/forecasts')
        raise


def update():
    """Forecast every newly listed match and push the batch. Does nothing if the fixture list hasn't changed."""
    STORE.mkdir(parents=True, exist_ok=True)
    gate = (STORE / 'running').open('w')
    fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
    git('fetch', '-q', 'origin', 'forecasts')
    git('reset', '-q', '--hard', 'origin/forecasts')
    save_signatures()
    tag_file = STORE / 'fixtures.etag'
    body, tag, clock = download('fixtures.csv', tag_file.read_text() if tag_file.exists() else None)
    now = datetime.now(timezone.utc)
    if abs(now - datetime.strptime(clock, '%a, %d %b %Y %H:%M:%S %Z').replace(tzinfo=timezone.utc)) > timedelta(minutes=2):
        raise ValueError('This computer has the wrong time')
    if body is None:
        return 'Nothing new'
    batches, previous = load_batches(BRANCH)
    targets = wanted(fixtures(body), batches, now)
    if targets:
        year = season(date.fromisoformat(targets[0]['date']))
        frozen = json.loads((BRANCH / f'season-{year}.json').read_text())
        if json.loads((BRANCH / 'code.json').read_text()) != identity():
            raise ValueError('The code differs from the published version')
        files = {div: keep(download(f'mmz4281/{year % 100:02d}{(year + 1) % 100:02d}/{div}.csv')[0]) for div in TIERS}
        current = [r for div, sha in files.items() for r in results((STORE / f'{sha}.csv').read_bytes(), div, year)]
        known = [m for m in targets if season(date.fromisoformat(m['date'])) == year
                 and {m['home'], m['away']} <= set(frozen['rosters'][m['division']])]
        p = predict(past(range(FIRST, year)), year, current, known, frozen['rosters'], frozen['settings'],
                    json.loads((ROOT / 'research' / 'elo.json').read_text())['elo'])
        batch = dict(number=len(batches) + 1, previous=previous, made=stamp(now), season=digest(BRANCH / f'season-{year}.json'), code=digest(BRANCH / 'code.json'),
                     sources=files | {'fixtures': keep(body)}, matches=[m | {name: p[name][i] for name in NAMES} for i, m in enumerate(known)])
        publish(f'batches/{batch["number"]:04d}.json', text(batch), f'forecasts: batch {batch["number"]}, {len(known)} matches')
        save_signatures()
        skipped = [m for m in targets if m not in known]
        tag_file.write_text(tag)
        return f'Published batch {batch["number"]} with {len(known)} matches' + (f'. Unknown clubs: {skipped}' if skipped else '')
    tag_file.write_text(tag)
    return 'No new matches'


def save_signatures(wait=300):
    """Keep a copy of each signature beside its batch, so the proof doesn't depend on GitHub."""
    for path in sorted((BRANCH / 'batches').glob('*.json')):
        name, end = f'signatures/{path.stem}.jsonl', time.monotonic() + wait
        while not (BRANCH / name).exists():
            try:
                moment = signed_at(path)
            except subprocess.CalledProcessError:
                if time.monotonic() > end:
                    raise
                time.sleep(10)
                continue
            with tempfile.TemporaryDirectory() as folder:
                subprocess.run(['gh', 'attestation', 'download', str(path), '--repo', REPO], check=True, cwd=folder, stdout=subprocess.DEVNULL)
                publish(name, next(Path(folder).glob('*.jsonl')).read_text(), f'forecasts: signature of batch {int(path.stem)}, {stamp(moment)}')


def signed_at(path):
    """When the public log recorded a batch. Our own clock and commit dates don't count."""
    found = subprocess.run(['gh', 'attestation', 'verify', str(path), '--repo', REPO, '--source-ref', 'refs/heads/forecasts',
                            '--signer-workflow', f'{REPO}/.github/workflows/sign.yml', '--format', 'json'],
                           check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    times = [t['timestamp'] for a in json.loads(found) for t in a['verificationResult']['verifiedTimestamps']]
    return min(datetime.fromisoformat(t).astimezone(timezone.utc) for t in times)


def ledger(batches, signed, played, start=START):
    """Every league match from `start`, in order of kickoff, with its first valid forecast or None."""
    offers = defaultdict(list)
    for batch, moment in zip(batches, signed, strict=True):
        for m in batch['matches']:
            offers[m['division']].append((moment, m))
    rows = []
    for (day, div, home, away), margin, _, began in sorted(played, key=lambda r: (r[3], r[0][1:])):
        if began < start:
            continue
        found = [m for moment, m in offers[div] if covers(m, home, away, date.fromisoformat(day))
                 and stamp(moment + SIGNED) <= min(began, m['kickoff'])]
        rows.append(dict(kickoff=began, division=div, home=home, away=away, outcome=0 if margin > 0 else 1 if margin == 0 else 2,
                         forecast=found[0] if found else None))
    return rows


def interval(values, weeks, level):
    """Mean and half-width. The variance is the larger of weekly clusters and the same with four weeks of carry-over."""
    values, weeks = np.asarray(values, float), np.asarray(weeks)
    sums = np.bincount(weeks - weeks.min(), values - values.mean())
    clusters, square = len(set(weeks)), sums @ sums
    carried = square + 2 * sum((1 - lag / 5) * (sums[lag:] @ sums[:-lag]) for lag in range(1, 5) if lag < len(sums))
    error = np.sqrt(max(clusters / (clusters - 1) * square, carried)) / len(values)
    return float(values.mean()), float(student.ppf(level, clusters - 1) * error)


def judge(rows):
    """The published test. A missed match keeps its place with a lead of zero."""
    weeks = np.array([(date.fromisoformat(r['kickoff'][:10]) - date(2026, 7, 1)).days // 7 for r in rows])
    have = np.array([r['forecast'] is not None for r in rows])
    y = np.array([r['outcome'] for r in rows])
    p = {n: np.array([r['forecast'][n] if r['forecast'] else [1 / 3] * 3 for r in rows]) for n in NAMES}
    loss = {n: -np.log(v[np.arange(len(y)), y] / v.sum(1)) for n, v in p.items()}
    report = dict(matches=len(rows), coverage=float(have.mean()), against={}, calibration={})
    for name in ('elo', 'base'):
        mean, half = interval(loss[name] - loss['clue'], weeks, .95)
        report['against'][name] = dict(lead=mean, lower=mean - half, passed=bool(mean >= MINIMUM and mean - half > 0))
    share = p['clue'][have, 0] + p['clue'][have, 1] / 2
    points, index = 1 - y[have] / 2, np.argsort(share, kind='stable')
    for name, part in zip(('weak', 'middle', 'strong'), np.array_split(index, 3), strict=True):
        report['calibration'][name] = interval(100 * (points - share)[part], weeks[have][part], .95)
    report['calibration']['draws'] = interval(100 * (p['clue'][have, 1] - (y[have] == 1)), weeks[have], .95)
    report['calibration'] = {n: dict(error=m, low=m - h, high=m + h, failed=bool(abs(m) - h > LIMITS[n]))
                             for n, (m, h) in report['calibration'].items()}
    report['passed'] = (len(rows) == SIZE and report['coverage'] >= COVERAGE and all(a['passed'] for a in report['against'].values())
                        and not any(c['failed'] for c in report['calibration'].values()))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['season', 'update'])
    parser.add_argument('--year', type=int)
    args = parser.parse_args()
    if not os.environ.get('OPENBLAS_NUM_THREADS'):
        raise ValueError('Set OPENBLAS_NUM_THREADS')
    if args.step == 'update':
        print(update())
        return
    # Before a season's first forecast: its club lists and the settings fitted from the four seasons before.
    STORE.mkdir(parents=True, exist_ok=True)
    code = f'{args.year % 100:02d}{(args.year + 1) % 100:02d}'
    files = {div: keep(download(f'mmz4281/{code}/{div}.csv')[0]) for div in TIERS}
    rosters = rosters_of([r for div, sha in files.items() for r in results((STORE / f'{sha}.csv').read_bytes(), div, args.year)])
    if not (BRANCH / 'code.json').exists():
        publish('code.json', text(identity()), 'forecasts: hashes of the code')
    settings = settle(past(range(args.year - 4, args.year)), args.year, rosters)
    publish(f'season-{args.year}.json', text(dict(year=args.year, rosters=rosters, settings=settings, code=identity())),
            f'forecasts: clubs and settings for {args.year}')


if __name__ == '__main__':
    main()
