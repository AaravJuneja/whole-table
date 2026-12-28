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
from research.confirm import ALIAS as KNOWN, records
from research.domestic import Domestic, forecast
from research.elo import elo
from research.fresh import RAW, ROOT, write
from research.weekly import probabilities


TIERS = dict(E0=1, E1=2, E2=3, E3=4, EC=5, SC0=1, SC1=2, SC2=3, SC3=4, D1=1, D2=2, SP1=1, SP2=2,
             I1=1, I2=2, F1=1, F2=2, P1=1, N1=1, B1=1, T1=1, G1=1)
NINE = ('E0', 'E1', 'SP1', 'SP2', 'D1', 'I1', 'F1', 'P1', 'N1')
COUNTRY = dict(E='ENG', EC='ENG', SC='SCO', D='GER', SP='ESP', I='ITA', F='FRA', P='POR', N='NED', B='BEL', T='TUR', G='GRE')
ALIAS = {**KNOWN, 'Waasland-Beveren': 'Beveren', 'Erzurum BB': 'Erzurumspor'}  # both renamed in 2022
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
SETTLED = timedelta(days=30)
UNTIMED = '?'  # ends the kickoff of a result listed without a time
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


def end_of(day):
    """Midnight in the UK, which isn't always 24 hours after the last one."""
    return kickoff(day + timedelta(days=1), None)


def stamp(moment):
    return moment.strftime('%Y-%m-%dT%H:%MZ')


def results(data, div, year):
    """One division's finished matches as [day, division, home, away], capped home margin, log shot ratio, kickoff."""
    rows, seen = [], set()
    for line, row in records(data, div, f'{div} {year}'):
        if not {'HomeTeam', 'AwayTeam', 'FTHG', 'FTAG'} <= set(row):
            raise ValueError(f'Unexpected columns in {div} {year}')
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
        rows.append(([day.isoformat(), div, home, away], max(-3, min(3, goals[0] - goals[1])), ratio, stamp(kickoff(day, cell('Time'))) + ('' if cell('Time') else UNTIMED)))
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
    p = {name: np.round(v, 8) for name, v in p.items()}
    for name, v in p.items():
        if not np.isfinite(v).all() or not (v > 0).all() or not np.allclose(v.sum(1), 1, atol=1e-7):
            raise ArithmeticError(f'Invalid {name} forecast')
    return {name: v.tolist() for name, v in p.items()}


def identity():
    return {file: digest(ROOT / file) for file in CODE}


def latest_code():
    return max((BRANCH / 'code').glob('*.json'))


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


def season_file(year, div):
    return f'mmz4281/{year % 100:02d}{(year + 1) % 100:02d}/{div}.csv'


def fetch_season(year):
    """Keep every division's file for one season and return their hashes."""
    return {div: keep(path.read_bytes() if (path := past_file(year, div)).exists() else download(season_file(year, div))[0]) for div in TIERS}


def stored(year, files):
    """All matches of one season, read from the files with these hashes."""
    rows = []
    for div, sha in files.items():
        path = STORE / f'{sha}.csv'
        if digest(path) != sha:
            raise ValueError(f'Changed file for {div} {year}')
        rows += results(path.read_bytes(), div, year)
    return rows


def rosters_of(rows):
    clubs = defaultdict(set)
    for (_, div, *pair), *_ in rows:
        clubs[div].update(pair)
    return {div: sorted(names) for div, names in sorted(clubs.items())}


def git(*command):
    if not (BRANCH / '.git').is_file():  # without it Git would act on the main checkout
        raise ValueError(f'{BRANCH} is not a worktree')
    return subprocess.run(['git', '-C', str(BRANCH), *command], check=True, text=True, stdout=subprocess.PIPE, timeout=300).stdout.strip()


def publish(name, content, message):
    path = BRANCH / name
    path.parent.mkdir(exist_ok=True)
    with path.open('x') as file:
        file.write(content)
    try:
        git('add', '--', name)
        git('commit', '-q', '-m', message)
        git('push', '-q', 'origin', 'HEAD:forecasts')
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        git('reset', '-q', '--hard', 'origin/forecasts')
        raise


def update():
    """Forecast new matches, then save any missing signatures, even if the first part fails."""
    try:
        return extend()
    finally:
        save_signatures()


def extend():
    """Forecast every newly listed match and push the batch. Does nothing if the fixture list hasn't changed."""
    tag_file = STORE / 'fixtures.etag'
    body, tag, clock = download('fixtures.csv', tag_file.read_text() if tag_file.exists() else None)
    now = datetime.now(timezone.utc)
    if abs(now - datetime.strptime(clock, '%a, %d %b %Y %H:%M:%S %Z').replace(tzinfo=timezone.utc)) > timedelta(minutes=2):
        raise ValueError('This computer has the wrong time')
    if body is None:
        return 'Nothing new'
    batches, previous = load_batches(BRANCH)
    targets = wanted(fixtures(body), batches, now)
    if not targets:
        tag_file.write_text(tag)
        return 'No new matches'
    year = season(date.fromisoformat(targets[0]['date']))
    frozen = json.loads((BRANCH / f'season-{year}.json').read_text())
    if json.loads(latest_code().read_text()) != identity():
        raise ValueError('The code differs from the published version')
    known = [m for m in targets if season(date.fromisoformat(m['date'])) == year
             and {m['home'], m['away']} <= set(frozen['rosters'][m['division']])]
    if known:
        files = {div: keep(download(season_file(year, div))[0]) for div in TIERS}
        made = datetime.now(timezone.utc)
        history = {int(y): stored(int(y), kept) for y, kept in frozen['history'].items()}
        p = predict(history, year, stored(year, files), known, frozen['rosters'], frozen['settings'],
                    json.loads((ROOT / 'research' / 'elo.json').read_text())['elo'])
        batch = dict(number=len(batches) + 1, previous=previous, made=stamp(made),
                     season=digest(BRANCH / f'season-{year}.json'), code=digest(latest_code()),
                     sources=files | {'fixtures': keep(body)}, matches=[m | {name: p[name][i] for name in NAMES} for i, m in enumerate(known)])
        if known[0]['kickoff'] < stamp(datetime.now(timezone.utc) + SIGNED):  # the computer may have slept
            raise ValueError('Too close to kickoff, trying again without the first matches')
        publish(f'batches/{batch["number"]:04d}.json', text(batch), f'forecasts: batch {batch["number"]}, {len(known)} matches')
    if len(known) < len(targets):  # keep the old tag, so the next run tries these again
        raise ValueError(f'Published {len(known)} matches. Unknown clubs: {[m for m in targets if m not in known]}')
    tag_file.write_text(tag)
    return f'Published batch {batch["number"]} with {len(known)} matches'


def save_signatures(wait=300):
    """Keep a copy of each signature beside its batch, so the proof doesn't depend on GitHub."""
    end, unsigned = time.monotonic() + wait, []
    for path in sorted((BRANCH / 'batches').glob('*.json')):
        name = f'signatures/{path.stem}.jsonl'
        while not (BRANCH / name).exists():
            try:
                moment = signed_at(path)
            except subprocess.CalledProcessError as error:
                if error.returncode == 4:
                    raise ValueError('GitHub CLI is logged out') from error
                if time.monotonic() > end:
                    unsigned.append(path.stem)
                    break
                time.sleep(10)
                continue
            if moment is None:
                raise ValueError(f'The public log has no time for batch {path.stem}')
            with tempfile.TemporaryDirectory() as folder:
                subprocess.run(['gh', 'attestation', 'download', str(path), '--repo', REPO], check=True, cwd=folder, stdout=subprocess.DEVNULL, timeout=60)
                publish(name, next(Path(folder).glob('*.jsonl')).read_text(), f'forecasts: signature of batch {int(path.stem)}, {stamp(moment)}')
    if unsigned:
        run = json.loads(subprocess.run(['gh', 'run', 'list', '--repo', REPO, '--workflow', 'sign.yml', '--branch', 'forecasts', '--limit', '1',
                                         '--json', 'databaseId,conclusion'], check=True, text=True, stdout=subprocess.PIPE, timeout=60).stdout)
        if run and run[0]['conclusion'] not in ('', 'success'):
            subprocess.run(['gh', 'run', 'rerun', str(run[0]['databaseId']), '--repo', REPO], check=True, timeout=60)
        raise ValueError(f'Not signed yet: {unsigned}')


def signed_at(path, bundle=None):
    """When the public log recorded a batch, or None if the signature holds no such time. Our own clock and commit dates don't count."""
    found = subprocess.run(['gh', 'attestation', 'verify', str(path), '--repo', REPO, '--source-ref', 'refs/heads/forecasts',
                            '--signer-workflow', f'{REPO}/.github/workflows/sign.yml', '--format', 'json', *(['--bundle', str(bundle)] if bundle else [])],
                           check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60).stdout
    times = [t['timestamp'] for a in json.loads(found) for t in a['verificationResult']['verifiedTimestamps'] if t['type'] == 'Tlog']
    return min((datetime.fromisoformat(t).astimezone(timezone.utc) for t in times), default=None)


def moment_of(text):
    return datetime.strptime(text, '%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc)


def order(row):
    """Kickoff, division, home club, away club. A result listed without a time counts as the start of its day."""
    return row[3].removesuffix(UNTIMED), row[0][1:]


def ledger(batches, signed, played, start=START):
    """Every league match from `start`, in order of kickoff, with its first valid forecast or None. A batch never signed has None as its time."""
    offers = defaultdict(list)
    for batch, moment in zip(batches, signed, strict=True):
        for m in batch['matches']:
            if moment is not None:
                offers[m['division']].append((moment, m))
    rows = []
    for (day, div, home, away), margin, _, began in sorted(played, key=order):
        if began < start:
            continue
        found = [offer for offer in offers[div] if not began.endswith(UNTIMED) and covers(offer[1], home, away, date.fromisoformat(day))
                 and offer[0] + SIGNED <= min(moment_of(began), moment_of(offer[1]['kickoff']))]
        if found:
            offers[div].remove(found[0])  # one forecast, one result
        rows.append(dict(kickoff=began, date=day, division=div, home=home, away=away, outcome=0 if margin > 0 else 1 if margin == 0 else 2,
                         forecast=found[0][1] if found else None))
    return rows


def interval(values, weeks, level):
    """Mean and half-width, which is infinite with fewer than two weeks. The variance is the larger of weekly clusters and the same with four weeks of carry-over."""
    values, weeks = np.asarray(values, float), np.asarray(weeks)
    if len(set(weeks)) < 2:
        return float(values.mean()) if len(values) else 0., float('inf')
    sums = np.bincount(weeks - weeks.min(), values - values.mean())
    clusters, square = len(set(weeks)), sums @ sums
    carried = square + 2 * sum((1 - lag / 5) * (sums[lag:] @ sums[:-lag]) for lag in range(1, 5) if lag < len(sums))
    error = np.sqrt(max(clusters / (clusters - 1) * square, carried)) / len(values)
    return float(values.mean()), float(student.ppf(level, clusters - 1) * error)


def finite(value):
    return value if np.isfinite(value) else None


def judge(rows):
    """The published test. A missed match keeps its place with a lead of zero."""
    weeks = np.array([(date.fromisoformat(r['kickoff'][:10]) - date(2026, 7, 1)).days // 7 for r in rows])
    have = np.array([r['forecast'] is not None for r in rows])
    y = np.array([r['outcome'] for r in rows])
    p = {n: np.array([r['forecast'][n] if r['forecast'] else [1 / 3] * 3 for r in rows]) for n in NAMES}
    p = {n: v / v.sum(1, keepdims=True) for n, v in p.items()}
    loss = {n: -np.log(v[np.arange(len(y)), y]) for n, v in p.items()}
    report = dict(matches=len(rows), coverage=float(have.mean()), against={}, calibration={})
    for name in ('elo', 'base'):
        mean, half = interval(loss[name] - loss['clue'], weeks, .95)
        report['against'][name] = dict(lead=mean, lower=finite(mean - half), passed=bool(mean >= MINIMUM and mean - half > 0))
    share = p['clue'][have, 0] + p['clue'][have, 1] / 2
    points, index = 1 - y[have] / 2, np.argsort(share, kind='stable')
    for name, part in zip(('weak', 'middle', 'strong'), np.array_split(index, 3), strict=True):
        report['calibration'][name] = interval(100 * (points - share)[part], weeks[have][part], .95)
    report['calibration']['draws'] = interval(100 * (p['clue'][have, 1] - (y[have] == 1)), weeks[have], .95)
    report['calibration'] = {n: dict(error=m, low=finite(m - h), high=finite(m + h), failed=bool(abs(m) - h > LIMITS[n]))
                             for n, (m, h) in report['calibration'].items()}
    report['passed'] = (len(rows) == SIZE and report['coverage'] >= COVERAGE and all(a['passed'] for a in report['against'].values())
                        and not any(c['failed'] for c in report['calibration'].values()))
    return report


def cohort(played, now):
    """The first matches that count, once the last of them is old enough for its result to be settled."""
    rows = sorted((r for r in played if r[3] >= START), key=order)[:SIZE]
    ends = [end_of(date.fromisoformat(r[0][0])) if r[3].endswith(UNTIMED) else moment_of(r[3]) for r in rows]
    if len(rows) < SIZE or max(ends) > now - SETTLED:
        raise ValueError(f'Too early to decide: {len(rows)} of {SIZE} matches')
    return rows


def decide(years):
    """Freeze the matches and the source files, publish that choice, then score it once."""
    if (BRANCH / 'decision.json').exists():
        raise ValueError('Already decided')
    frozen = BRANCH / 'cohort.json'
    if not frozen.exists():
        files = {str(y): {div: keep(download(season_file(y, div))[0]) for div in TIERS} for y in years}
        rows = cohort([r for y, kept in files.items() for r in stored(int(y), kept)], datetime.now(timezone.utc))
        publish(frozen.name, text(dict(files=files, matches=[[r[3], *r[0]] for r in rows])), 'forecasts: the matches that decide the test')
    chosen = json.loads(frozen.read_text())
    listed = {tuple(m) for m in chosen['matches']}
    rows = [r for y, kept in chosen['files'].items() for r in stored(int(y), kept) if (r[3], *r[0]) in listed]
    batches, _ = load_batches(BRANCH)
    signed = []
    for batch in batches:
        name = f'{batch["number"]:04d}'
        bundle = BRANCH / 'signatures' / f'{name}.jsonl'
        signed.append(signed_at(BRANCH / 'batches' / f'{name}.json', bundle) if bundle.exists() else None)
    report = judge(ledger(batches, signed, rows))
    publish('decision.json', text(report), 'forecasts: the decision')
    return text(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['season', 'update', 'code', 'decide'])
    parser.add_argument('--year', type=int)
    parser.add_argument('--clubs', type=Path, help='full club lists by division, for a season that has not begun')
    args = parser.parse_args()
    if not os.environ.get('OPENBLAS_NUM_THREADS'):
        raise ValueError('Set OPENBLAS_NUM_THREADS')
    STORE.mkdir(parents=True, exist_ok=True)
    gate = (STORE / 'running').open('w')
    fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)  # one step at a time
    git('fetch', '-q', 'origin', 'forecasts')
    git('reset', '-q', '--hard', 'origin/forecasts')
    git('clean', '-fdq')
    if args.step == 'update':
        print(update())
    elif args.step == 'code':
        number = len(list((BRANCH / 'code').glob('*.json'))) + 1
        publish(f'code/{number:04d}.json', text(identity()), f'forecasts: hashes of the code, version {number}')
    elif args.step == 'decide':
        print(decide(range(2026, args.year + 1)))
    else:
        # Before a season's first forecast: its club lists, the files it learns from and the settings fitted on the last four seasons.
        history = {y: fetch_season(y) for y in range(FIRST, args.year)}
        rosters = json.loads(args.clubs.read_text()) if args.clubs else rosters_of(stored(args.year, {
            div: keep(download(season_file(args.year, div))[0]) for div in TIERS}))
        if set(rosters) != set(TIERS):
            raise ValueError('A division has no clubs')
        settings = settle({y: stored(y, history[y]) for y in range(args.year - 4, args.year)}, args.year, rosters)
        publish(f'season-{args.year}.json', text(dict(year=args.year, rosters=rosters, history=history, settings=settings)),
                f'forecasts: clubs and settings for {args.year}')


if __name__ == '__main__':
    main()
