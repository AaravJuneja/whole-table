"""The one-time test of the league model on 2012/13 to 2018/19. EXPERIMENTS.md holds the rule.

The same steps run on 2004/05 to 2011/12, the seasons the model was developed on. No step before `score` shows a score,
a loss or a strength, and errors name the place, never the value.
"""

import argparse
import fcntl
import io
import json
import os
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from types import ModuleType

import numpy as np
from scipy.optimize import linear_sum_assignment, minimize
from scipy.special import expit

from model.inputs import Fixture
from .confirm import ALIAS as KNOWN, records
from .domestic import Domestic, conditional, fit
from .europe import Europe, learn_spreads, weekly
from .fresh import RAW, ROOT, published, write
from .weekly import probabilities


HOME = ROOT / '.pilot-local' / 'sealed'
SOURCE = ROOT / 'refs' / 'schochastics' / 'football-data' / 'data' / 'results' / 'games.parquet'
SCORED, REHEARSED = range(2012, 2019), range(2004, 2012)
NINE = ('E0', 'E1', 'SP1', 'SP2', 'D1', 'I1', 'F1', 'P1', 'N1')
TOP = ('E0', 'SP1', 'D1', 'I1', 'F1', 'P1', 'N1')
TIER = dict(E0=1, E1=2, E2=3, E3=4, EC=5, SC0=1, SC1=2, SC2=3, SC3=4, D1=1, D2=2, I1=1, I2=2, F1=1, F2=2, B1=1, T1=1, G1=1, SP1=1, SP2=2, P1=1, N1=1)
TIERS = defaultdict(lambda: 1, TIER)
# The wide source's names for the top flights that Football-Data.co.uk also covers.
SHARED = dict(E0='england', SP1='spain', D1='germany', I1='italy', F1='france', P1='portugal', N1='netherlands', SC0='scotland', B1='belgium', T1='turkey', G1='greece')
PREFIX = dict(E='ENG', EC='ENG', SC='SCO', D='GER', SP='ESP', I='ITA', F='FRA', P='POR', N='NED', B='BEL', T='TUR', G='GRE')
ALIAS = {**KNOWN, 'Roda': 'Roda JC', 'Sparta Rotterdam': 'Sparta'}
UEFA = {'UEFA CL': 'Champions League', 'UEFA EL': 'Europa League'}
ELO = dict(every=(10, 20, 1.), ours=(15, 10, .85))  # K, UEFA K, share of a UEFA update that moves the whole league
SEED = 2026122810
KEPT = None  # path to bytes, inside `once`


@contextmanager
def once():
    """Read each file from disk a single time, so that what gets hashed is what gets used."""
    global KEPT
    KEPT = {}
    try:
        yield
    finally:
        KEPT = None


def contents(path):
    if KEPT is None:
        return path.read_bytes()
    if path not in KEPT:
        KEPT[path] = path.read_bytes()
    return KEPT[path]


def digest(path):
    return sha256(contents(path)).hexdigest()


def country(div):
    return PREFIX[div.rstrip('0123456789')]


def uefa_season(day):
    return day.year if (day.month, day.day) >= (6, 10) else day.year - 1


# Matches of one season are [season, date, competition, home, away, capped margin, log shot ratio], and a UEFA match ends with its venue.


class Seasons:
    def __init__(self, *paths):  # files, or dictionaries read from them
        self.data = {int(y): rows for p in paths for y, rows in (p if isinstance(p, dict) else json.loads(Path(p).read_text())).items()}

    def rows(self, year, wide=True):
        """Without `wide`, our nine divisions and every UEFA match. Clubs outside the nine then have no division."""
        members = {c: q[2] for q in self.data[year] if len(q) == 7 and (wide or q[2] in NINE) for c in q[3:5]}
        found = {}
        for q in self.data[year]:
            if len(q) == 8 or wide or q[2] in NINE:
                f = Fixture(year, date.fromisoformat(q[1]), q[2], '', q[3], q[4], members.get(q[3], ''), members.get(q[4], ''),
                            q[7] if len(q) == 8 else 'nominal', 'main')
                if f.key in found:
                    raise ValueError(f'A match is listed twice: {f.key}')
                found[f.key] = f, q[5], q[6]
        return sorted(found.values(), key=lambda r: (r[0].day, r[0].key))

    def load(self, year, wide):
        past, now = [r for y in range(year - 4, year) for r in self.rows(y, wide)], self.rows(year, wide)
        members = {}
        for f, *_ in past + now:
            for club, div in ((f.home, f.home_division), (f.away, f.away_division)):
                if div and members.setdefault((f.season, club), div) != div:
                    raise ValueError(f'{club} is in two divisions in {f.season}')
        return past, now, members


def land(club):
    # Our data still names many clubs of both after their shared league, which ended in 2006.
    name = club.split(':')[0]
    return 'serbia-and-montenegro' if name in ('serbia', 'montenegro') else name


def abroad(f):
    return f.competition in UEFA.values() and land(f.home) != land(f.away)


def league(f):
    return f.competition in NINE


def forecast(seasons, year):
    """Every forecast of one season except Elo's. Nothing here is printed."""
    before = lambda rows: [r for r in rows if r[0].day < date(year, 6, 10)]
    past, now, members = seasons.load(year, False)
    x = fit(Domestic(before(past), [f for f, *_ in now], members, year, TIERS, 'clue'))[2]
    wide_past, wide_now, wide_members = seasons.load(year, True)
    fixtures = [f for f, *_ in wide_now]
    targets = [f for f in fixtures if abroad(f) or league(f)]
    spreads = learn_spreads(wide_past, wide_members, year, TIERS, x)
    p = dict(clue=weekly(wide_past, wide_now, targets, wide_members, TIERS, year, x, spreads))
    july = Europe(before(wide_past), targets, wide_members, year, TIERS, spreads)
    p['july'] = probabilities(july, x)
    state = conditional(july, x)[0]
    thirds = {}
    for div in NINE:
        clubs = sorted(july.rosters[div], key=lambda c: (-state[july.index['club', year, c]], c))
        n = len(clubs) // 3
        thirds.update({c: 0 if i < n else 2 if i >= len(clubs) - n else 1 for i, c in enumerate(clubs)})
    y = fit(Domestic(before(wide_past), fixtures, wide_members, year, TIERS, 'base'))[2]
    p['base'] = plain(wide_past, wide_now, targets, wide_members, year, y, 'base')
    narrow = {f.key: f for f, *_ in now}
    p['narrow'] = plain(past, now, [narrow[f.key] for f in targets], members, year, x, 'clue')
    for name, q in p.items():
        if not sound(q, len(targets)):
            raise ArithmeticError(f'Invalid {name} forecast in {year}')
    return dict(keys=[[str(k) for k in f.key] for f in targets], settings=dict(clue=x.tolist(), base=y.tolist()), spreads=spreads,
                thirds=thirds, p={n: q.tolist() for n, q in p.items()})


def sound(p, count):
    """Whether these are `count` rows of home, draw and away chances, each a plain number strictly between 0 and 1."""
    if isinstance(p, list) and any(type(v) is not float for row in p for v in row):
        return False
    p = np.asarray(p)
    return p.dtype == float and p.shape == (count, 3) and bool(((p > 0) & (p < 1)).all() and np.allclose(p.sum(1), 1, rtol=0, atol=1e-9))


def split(thirds, rosters):
    """Whether each division's clubs fall into equal strong (0) and weak (2) groups, with extra clubs in the middle (1)."""
    placed = [(sorted(map(str, (thirds.get(c) for c in clubs))), len(clubs), len(clubs) // 3) for clubs in rosters.values()]
    return all(type(v) is int for v in thirds.values()) and all(have == ['0'] * n + ['1'] * (size - 2 * n) + ['2'] * n for have, size, n in placed)


def plain(past, now, targets, members, year, x, version):
    """Weekly forecasts of the models without our changes."""
    start, weeks = date(year, 7, 1), defaultdict(list)
    for i, f in enumerate(targets):
        weeks[(f.day - start).days // 7].append(i)
    p = np.empty((len(targets), 3))
    for week, index in sorted(weeks.items()):
        seen = [r for r in past + now if r[0].day < start + timedelta(7 * week)]
        p[index] = probabilities(Domestic(seen, [targets[i] for i in index], members, year, TIERS, version), x)
    return p


def ratings(seasons, last, K, KU, share, HA=65, weight=1., carry=.9, low=150):
    """Rating gaps over 400 before every match. A club has its own rating and its league a level, and UEFA results move both."""
    club, level, gaps, before = {}, defaultdict(float), {}, {}
    for year in range(2000, last + 1):
        rows = seasons.rows(year)
        members = {c: d for f, *_ in rows for c, d in ((f.home, f.home_division), (f.away, f.away_division)) if d}
        group = {c: country(d) if d in TIER else d for c, d in members.items()}
        rosters = defaultdict(set)
        for c, d in members.items():
            rosters[d].add(c)
        known = set().union(*before.values())
        for d, clubs in rosters.items():
            gone = [club[c] for c in before.get(d, ()) if c not in clubs]
            start = np.mean(gone) if gone else -low * (TIERS[d] - 1)
            for c in clubs:
                if c not in known or c not in club:
                    club[c] = start
            mean = np.mean([club[c] for c in clubs])
            for c in clubs:
                club[c] = mean + carry * (club[c] - mean)
        before = rosters
        days = defaultdict(list)
        for f, margin, _ in rows:
            days[f.day].append((f, margin))
        for _, matches in sorted(days.items()):
            moves, shifts = defaultdict(float), defaultdict(float)
            for f, margin in matches:
                a, b = (group.get(c, c.split(':')[0]) for c in (f.home, f.away))
                for c in (f.home, f.away):
                    club.setdefault(c, -100.)
                gap = club[f.home] - club[f.away] + HA * (f.venue != 'neutral') + (level[a] - level[b] if a != b else 0)
                gaps[f.key] = gap / 400
                e = (1 + weight * max(0, abs(margin) - 1)) * ((margin > 0) + .5 * (margin == 0) - 1 / (1 + 10**(-gap / 400)))
                size, part = (KU, share) if a != b else (K, 0.)
                shifts[a] += size * part * e
                shifts[b] -= size * part * e
                moves[f.home] += size * (1 - part) * e
                moves[f.away] -= size * (1 - part) * e
            for c, e in moves.items():
                club[c] += e
            for a, e in shifts.items():
                level[a] += e
    return gaps


def chances(q, x):
    home, away = expit(q[0] * x + q[2] - q[1]), expit(-q[0] * x - q[2] - q[1])
    return np.stack([home, 1 - home - away, away], 1)


def elo(seasons, scored, tuning):
    """Rating gaps turned into chances with a curve fitted on the UEFA matches of every earlier season from 2001/02."""
    gaps = ratings(seasons, scored[-1], *tuning)
    past = {y: [(gaps[f.key], outcome(g)) for f, g, _ in seasons.rows(y) if f.competition in UEFA.values()] for y in range(2001, scored[-1] + 1)}
    found = {}
    for year in scored:
        x, y = map(np.array, zip(*(r for s in range(2001, year) for r in past[s])))
        cost = lambda q: (-np.log(np.clip(chances(q, x)[np.arange(len(y)), y], 1e-9, 1)).sum() + .5 * ((q[0] - 2.3) / 2)**2
                          + .5 * ((q[1] - .55) / .5)**2 + .5 * (q[2] / .3)**2)
        curve = minimize(cost, [2.3, .55, 0], method='Nelder-Mead')
        targets = [f for f, *_ in seasons.rows(year) if abroad(f)]
        p = chances(curve.x, np.array([gaps[f.key] for f in targets]))
        if not curve.success or not sound(p, len(targets)):
            raise ArithmeticError(f'Invalid Elo forecast in {year}')
        found[year] = {'|'.join(map(str, f.key)): q for f, q in zip(targets, p.tolist(), strict=True)}
    return found


def outcome(margin):
    return 0 if margin > 0 else 1 if margin == 0 else 2


def bias(p, sides):
    """Turns outcomes into points minus forecast of each country's clubs, and draws, in SDs under the forecasts."""
    share = p[:, 0] + .5 * p[:, 1]
    weight = np.vstack([sides, np.ones(len(p))])
    value = np.stack([share, p[:, 1]])
    spread = np.stack([p[:, 0] + .25 * p[:, 1] - share**2, p[:, 1] * (1 - p[:, 1])])
    which = np.array([0] * len(sides) + [1])
    sd = np.sqrt((weight**2 * spread[which]).sum(1))
    return lambda y: weight * (np.stack([1 - y / 2, y == 1])[which] - value[which]) / sd[:, None]


def limit(p, sides, rng, draws=20000):
    """The 95% point of the largest absolute sum if the forecasts are right. It needs no result."""
    gaps, edges = bias(p, sides), np.cumsum(p, 1)[:, :2]
    return float(np.quantile([abs(gaps((rng.random(len(p))[:, None] > edges).sum(1)).sum(1)).max() for _ in range(draws)], .95))


def groups(fixtures):
    """Which matches involve our clubs, which are between them, and the side of each country's top flight."""
    home, away = (np.array([getattr(f, side) for f in fixtures]) for side in ('home_division', 'away_division'))
    one, two = np.isin(home, NINE), np.isin(away, NINE)
    return one | two, one & two, np.array([(home == d) * 1. - (away == d) for d in TOP])


def frame(seasons, sealed, scored):
    """The matches with their sealed forecasts, by season. Outcomes stay in the first column."""
    uefa, domestic = [], []
    for year in scored:
        rows = [(list(map(str, f.key)), f, g) for f, g, _ in seasons.rows(year) if abroad(f) or league(f)]
        keys, played, rosters = [r[0] for r in rows], {'|'.join(r[0]) for r in rows if not league(r[1])}, defaultdict(set)
        for _, f, _ in rows:
            if league(f):
                rosters[f.competition] |= {f.home, f.away}
        if sealed[year]['keys'] != keys or any(sealed['elo'][n][str(year)].keys() != played for n in ELO):
            raise ValueError(f'The forecasts of {year} do not cover every match once')
        if (not all(sound(sealed[year]['p'][n], len(keys)) for n in ('clue', 'base', 'july', 'narrow'))
                or not all(sound(list(sealed['elo'][n][str(year)].values()), len(played)) for n in ELO)
                or not split(sealed[year]['thirds'], rosters)):
            raise ValueError(f'Invalid forecasts of {year}')
        for (key, f, g), *p in zip(rows, *(sealed[year]['p'][n] for n in ('clue', 'base', 'july', 'narrow')), strict=True):
            if league(f):
                domestic.append((year, f, outcome(g), p))
            else:
                name = '|'.join(key)
                uefa.append((year, f, outcome(g), [*p, sealed['elo']['every'][str(year)][name], sealed['elo']['ours'][str(year)][name]]))
    return uefa, domestic


def pair(ours, theirs):
    """Match two sources' club names in one league season from fixture dates alone."""
    names, idents = (sorted({c for _, *clubs in rows for c in clubs}) for rows in (ours, theirs))
    votes, days = np.zeros((len(idents), len(names))), defaultdict(list)
    for day, home, away in ours:
        days[day].append((names.index(home), names.index(away)))
    for day, home, away in theirs:
        home, away = idents.index(home), idents.index(away)
        for near in (-1, 0, 1):
            for h, a in days[day + timedelta(near)]:
                votes[home, h] += 1
                votes[away, a] += 1
    return {idents[i]: names[j] for i, j in zip(*linear_sum_assignment(-votes))}


def identify(football, wide):
    """One name for each club of the shared leagues. Both arguments hold (day, home, away) by (division, season)."""
    votes = defaultdict(Counter)
    for key, theirs in wide.items():
        for ident, name in pair(football[key], theirs).items():
            votes[ident][name] += 1
    names = {i: c.most_common(1)[0][0] for i, c in votes.items()}
    unsure = {i: dict(c) for i, c in votes.items() if len(c) > 1}
    missing = Counter()
    for key, theirs in wide.items():
        have = defaultdict(list)
        for day, home, away in theirs:
            have[names[home], names[away]].append(day)
        for day, home, away in football[key]:
            if not any(abs((d - day).days) <= 3 for d in have[home, away]):
                missing[key] += 1
    return names, unsure, missing


FINALS = {
    'UEFA CL': ('2001-05-23', '2002-05-15', '2003-05-28', '2004-05-26', '2005-05-25', '2006-05-17', '2007-05-23', '2008-05-21', '2009-05-27', '2010-05-22',
                '2011-05-28', '2012-05-19', '2013-05-25', '2014-05-24', '2015-06-06', '2016-05-28', '2017-06-03', '2018-05-26', '2019-06-01'),
    'UEFA EL': ('2001-05-16', '2002-05-08', '2003-05-21', '2004-05-19', '2005-05-18', '2006-05-10', '2007-05-16', '2008-05-14', '2009-05-20', '2010-05-12',
                '2011-05-18', '2012-05-09', '2013-05-15', '2014-05-14', '2015-05-27', '2016-05-18', '2017-05-24', '2018-05-16', '2019-05-29')}
# Matches with no home side unless this club played, which was then at home. The last one covers a preliminary round held in Gibraltar.
HOSTS = {'2002-05-08': 'Feyenoord', '2005-05-18': 'Sporting CP', '2012-05-19': 'Bayern', '2018-06-26': 'Lincoln', '2018-06-29': 'Lincoln'}
# Awarded by UEFA: date and a part of the home club's name.
AWARDED = (('2012-08-02', 'Arsenal'), ('2012-08-09', 'Anorthosis'), ('2014-08-06', 'Celtic'), ('2015-07-30', 'Kuk'))


def source(first, last, blind=False):
    """European rows of the wide source as dictionaries, league seasons split on 1 July and UEFA seasons on 10 June.

    `blind` leaves the score columns unread and calls every match 0-0."""
    import polars as pl
    names = ['date', 'full_time', 'competition', 'home_ident', 'away_ident', 'home_country', 'away_country', 'level', *([] if blind else ['gh', 'ga'])]
    rows = (pl.scan_parquet(io.BytesIO(contents(SOURCE))).filter((pl.col('continent').str.to_lowercase() == 'europe') & (pl.col('date') >= date(first, 6, 10))
                                           & (pl.col('date') < date(last + 1, 7, 1))).select(names).collect().to_dicts())
    national, uefa = defaultdict(list), []
    for r in rows:
        day = r['date']
        if blind:
            r.update(gh=0, ga=0)
        if r['level'] == 'national':
            year = day.year if day.month >= 7 else day.year - 1
            if first <= year <= last:
                national[r['competition'], year].append(r)
        elif r['competition'] in UEFA and first <= uefa_season(day) <= last:
            uefa.append(r | {'season': uefa_season(day)})
    return national, uefa


def setting(r):
    """Ground of a UEFA match: 'home', 'neutral', or 'away' when the listed away side was at its own ground."""
    day = r['date'].isoformat()
    if day not in FINALS[r['competition']] and not (day in HOSTS and r['competition'] == 'UEFA CL'):
        return 'home'
    host = HOSTS.get(day)
    return 'home' if host and host in r['home_ident'] else 'away' if host and host in r['away_ident'] else 'neutral'


def awarded(r):
    return any(r['date'].isoformat() == day and part in r['home_ident'] for day, part in AWARDED)


def build(football, first, last, blind=False):
    """Seasons from both sources. `football` holds (day, home, away, margin, shots) by (division, season)."""
    national, uefa = source(first, last, blind)
    shared = {(d, y): [(r['date'], r['home_ident'], r['away_ident']) for r in national[n, y]] for d, n in SHARED.items() for y in range(first, last + 1)}
    label, unsure, missing = identify({k: [r[:3] for r in football[k]] for k in shared}, shared)
    label = dict(label)
    notes, seasons, where = Counter(), defaultdict(list), {}
    for (div, year), rows in football.items():
        for day, home, away, margin, shots in rows:
            for c in (home, away):
                if where.setdefault((year, c), div) != div:
                    raise ValueError(f'{c} is in two divisions in {year}')
            seasons[year].append([year, day.isoformat(), div, home, away, margin, shots])
    for (name, year), rows in national.items():
        if name in SHARED.values():
            continue
        for r in rows:
            home, away = (label.setdefault(r[i], f'{name}:{r[i]}') for i in ('home_ident', 'away_ident'))
            if where.setdefault((year, home), name) != name or where.setdefault((year, away), name) != name or home == away:
                notes['league rows of clubs in two leagues, left out'] += 1
                continue
            seasons[year].append([year, r['date'].isoformat(), name, home, away, capped(r['gh'] - r['ga']) if r['full_time'] == 'F' else 0, None])
    prefixes = {name: country(d) for d, name in SHARED.items()}
    legs = defaultdict(list)
    for r in uefa:
        legs[r['competition'], r['home_ident'], r['away_ident']].append(r)
    for r in uefa:
        if awarded(r):
            notes['awarded, left out'] += 1
            continue
        home, away = (label.setdefault(r[f'{s}_ident'], f'{prefixes.get(r[s + "_country"], r[s + "_country"])}:{r[f"{s}_ident"]}') for s in ('home', 'away'))
        margin = r['gh'] - r['ga']
        if r['full_time'] != 'F':
            # The first leg is the last meeting at the other ground in the 30 days before.
            other = max((q for q in legs[r['competition'], r['away_ident'], r['home_ident']] if 0 < (r['date'] - q['date']).days <= 30),
                        key=lambda q: q['date'], default=None)
            if other:
                if awarded(other):
                    raise ValueError(f'Extra time after an awarded first leg on {r["date"]}')
                margin = other['gh'] - other['ga']
                notes['second legs with extra time'] += 1
            else:
                margin = 0
                notes['single matches with extra time'] += 1
        place = setting(r)
        if place == 'away':
            home, away, margin = away, home, -margin
        seasons[r['season']].append([r['season'], r['date'].isoformat(), UEFA[r['competition']], home, away, capped(margin), None,
                                     'neutral' if place == 'neutral' else 'nominal'])
    return dict(sorted(seasons.items())), dict(names=label, unsure=unsure, missing={f'{d} {y}': n for (d, y), n in missing.items()}, notes=dict(notes))


def capped(margin):
    return max(-3, min(3, int(margin)))


LIST = ROOT / 'research' / 'sealed-matches.csv'
NAMES = ROOT / 'research' / 'sealed-names.json'
NEW = RAW / 'sealed'
CODE = ('model/inputs.py', 'model/strength.py', 'research/confirm.py', 'research/domestic.py', 'research/europe.py', 'research/fresh.py',
        'research/sealed.py', 'research/weekly.py', 'requirements-nuts.txt')
SIZE = dict(E0=20, E1=24, SP1=20, SP2=22, D1=18, I1=20, F1=20, P1=18, N1=18)  # clubs in each division in these seasons
SMALLER = {(2012, 'P1'): 16, (2013, 'P1'): 16}
SECOND = {(2013, 'Wigan'): 'E1'}  # our only second-tier club in UEFA competitions in these seasons
# Home matches played in another country: season, a part of the club's name, date if only one.
ABROAD = ((2013, 'Dynamo Kyiv', '2014-02-20'), (2014, 'Maccabi Tel Aviv', None), (2014, 'Hapoel Tel Aviv', None), (2014, 'Hapoel Be', None),
          (2014, 'Kiryat Shmona', None), (2017, 'Europa (', None), (2017, 'Lincoln Red Imps', None), (2017, "St Joseph", None),
          (2018, 'Tre Fiori', None), (2018, 'Folgore', None), (2018, 'La Fiorita', '2018-08'), (2018, 'Druids', '2018-06-28'))


def fixtures():
    """The scored UEFA matches without reading a score column."""
    import polars as pl
    columns = ['date', 'competition', 'home_ident', 'away_ident', 'home_country', 'away_country', 'level']
    rows = (pl.scan_parquet(io.BytesIO(contents(SOURCE))).filter((pl.col('continent').str.to_lowercase() == 'europe') & (pl.col('date') >= date(2012, 6, 10))
                                           & (pl.col('date') < date(2019, 6, 10))).select(columns).collect().to_dicts())
    divisions, found = {}, []
    for r in rows:
        if r['level'] == 'national':
            year = r['date'].year if r['date'].month >= 7 else r['date'].year - 1
            for side in ('home', 'away'):
                divisions[year, r[f'{side}_ident']] = r['competition']
    for r in sorted((r for r in rows if r['competition'] in UEFA), key=lambda r: (r['date'], r['competition'], r['home_ident'])):
        year = uefa_season(r['date'])
        # A club belongs to the country of the league it plays in, so Vaduz is Swiss here.
        lands = [divisions.get((year, r[f'{s}_ident']), r[f'{s}_country']) for s in ('home', 'away')]
        home, away = (next((d for (y, part), d in SECOND.items() if y == year and part in r[f'{s}_ident']),
                           next((d for d in TOP if SHARED[d] == divisions.get((year, r[f'{s}_ident']))), '')) for s in ('home', 'away'))
        moved = any(year == y and part in r['home_ident'] and r['date'].isoformat().startswith(day or '') for y, part, day in ABROAD)
        same = land(lands[0]) == land(lands[1])
        note = 'awarded' if awarded(r) else 'same country' if same else ''
        found.append([year, r['date'].isoformat(), UEFA[r['competition']], r['home_ident'], r['away_ident'], home, away, setting(r), 'yes' if moved else '', note])
    return found


def league_file(year, div):
    return (NEW if div in NINE else RAW / 'weekly-confirmation') / f'{div}-{year % 100:02d}{(year + 1) % 100:02d}.csv'


def football(years, blind=False):
    """Football-Data.co.uk's 22 divisions. Seasons to 2011/12 come from the development file, with the same names.

    `blind` leaves later goals and shots unread and calls every match 0-0."""
    found = defaultdict(list)
    for year in years:
        if year < 2012:
            for q in json.loads(contents(HOME / 'development.json'))[str(year)]:
                if q[2] in TIER:
                    found[q[2], year].append((date.fromisoformat(q[1]), *q[3:]))
            continue
        for div in TIER:
            found[div, year] = [(day, home, away, 0, None) for day, home, away, done, _ in listing(year, div) if done] if blind else list(results(year, div))
    return found


def listed():
    lines = [line.split(',') for line in contents(LIST).decode().splitlines()[1:]]
    return [[int(q[0]), *q[1:]] for q in lines]


def sources():
    """Hashes of the files the test reads and that we held before the rule was published."""
    return {p.name: digest(p) for p in (SOURCE, HOME / 'development.json', *(league_file(y, d) for y in SCORED for d in TIER if d not in NINE))}


def check(seasons, names):
    """The seasons must hold exactly the published matches, with the same sides, grounds and groups."""
    want, have = [], set()
    for year, day, competition, home, away, one, two, place, _, note in listed():
        if not note:
            sides = [(names[home], one), (names[away], two)]
            want.append((year, day, competition, *(sides[::-1] if place == 'away' else sides), 'neutral' if place == 'neutral' else 'nominal'))
    for year in SCORED:
        for f, *_ in seasons.rows(year):
            if abroad(f):
                have.add((year, f.day.isoformat(), f.competition, (f.home, f.home_division if f.home_division in NINE else ''),
                          (f.away, f.away_division if f.away_division in NINE else ''), f.venue))
    if len(set(want)) != len(want):
        raise ValueError('Two listed matches became one')
    want = set(want)
    if want != have:
        raise ValueError(f'The match list differs: {sorted(want - have)[:5]} against {sorted(have - want)[:5]}')


def listing(year, div, path=None):
    """Date, clubs, whether there is a result, and the row itself, for each row of a league file. Goals and shots stay unread text."""
    path = path or league_file(year, div)
    for line, row in records(contents(path), div, path.name):
        cell = lambda *names: next((v for n in names if (v := (row.get(n) or '').strip())), '')
        clubs, goals = [cell('HomeTeam', 'HT'), cell('AwayTeam', 'AT')], [cell('FTHG', 'HG'), cell('FTAG', 'AG')]
        if any(clubs) or any(goals):
            day, done = cell('Date'), all(clubs) and all(goals)
            try:
                day = datetime.strptime(day, '%d/%m/%Y' if len(day.split('/')[-1]) == 4 else '%d/%m/%y').date()
            except ValueError:
                if done:
                    raise ValueError(f'Unreadable date in {path.name}, row {line}') from None
            clubs = [f'{country(div)}:{ALIAS.get(c, c)}' if c else '?' for c in clubs]
            if done and (clubs[0] == clubs[1] or not date(year, 7, 1) <= day <= date(year + 1, 6, 30)):
                raise ValueError(f'Invalid match in {path.name}, row {line}')
            yield day, *clubs, done, (line, goals, [cell('HS'), cell('AS')])


def results(year, div, path=None):
    """Every match with a result: date, clubs, capped home margin and log shot ratio."""
    path = path or league_file(year, div)
    for day, home, away, done, (line, goals, shots) in listing(year, div, path):
        if not done:
            continue
        try:
            goals, shots = [int(g) for g in goals], [float(s) for s in shots] if all(shots) else None
        except ValueError:
            raise ValueError(f'Unreadable goals or shots in {path.name}, row {line}') from None
        if min(goals) < 0 or shots and (min(shots) < 0 or not all(s.is_integer() for s in shots)):
            raise ValueError(f'Invalid goals or shots in {path.name}, row {line}')
        yield day, home, away, max(-3, min(3, goals[0] - goals[1])), float(np.log((shots[0] + .5) / (shots[1] + .5))) if shots and sum(shots) else None


def gaps(years):
    """What the league files lack, by name: matches of our nine divisions that aren't there, and rows without a result."""
    found = {}
    for year in years:
        for div in TIER:
            name, rows = league_file(year, div).name, list(listing(year, div))
            have, first = Counter((home, away) for _, home, away, done, _ in rows if done), {}
            for day, home, away, done, _ in rows:
                for c in (home, away) if done else ():
                    first[c] = min(first.get(c, day), day)
            # Results must not decide who is in a division, and a club that first appears after December isn't one of its clubs.
            if {c for r in rows for c in r[1:3]} - {'?'} != set(first):
                raise ValueError(f'A club of {name} has no result')
            if any(day > date(year, 12, 31) for day in first.values()):
                raise ValueError(f'A club of {name} first appears after December')
            if div in NINE and len(first) != SMALLER.get((year, div), SIZE[div]):
                raise ValueError(f'{name} has {len(first)} clubs')
            if div in NINE and max(have.values()) > 1:
                raise ValueError(f'A match is listed twice in {name}')
            absent = [f'{a} v {b}' for a in sorted(first) for b in sorted(first) if a != b and not have[a, b]] if div in NINE else []
            blank = [f'{home} v {away}' for _, home, away, done, _ in rows if not done]
            if absent or blank:
                found[name] = dict(absent=absent, without_result=blank)
    return found


def moved(names):
    """Keys of the listed matches played in another country."""
    return ['|'.join((q[1], q[2], *(names[c] for c in (q[3:5] if q[7] != 'away' else q[4:2:-1])))) for q in listed() if q[8] and not q[9]]


def download():
    """Fetch each season file of our nine divisions once, and check its columns, dates and names."""
    from .live import download as fetch
    import time
    NEW.mkdir(exist_ok=True)
    for year in SCORED:
        for div in NINE:
            path = league_file(year, div)
            if not path.exists():
                body = fetch(f'mmz4281/{path.stem[-4:]}/{div}.csv')[0]
                part = path.with_suffix('.part')
                try:
                    part.write_bytes(body)
                    if not list(results(year, div, part)):
                        raise ValueError(f'{path.name} has no results')
                    part.rename(path)
                finally:
                    part.unlink(missing_ok=True)
                time.sleep(1.5)
            rows = list(results(year, div))
            if not rows:
                raise ValueError(f'{path.name} has no results')
            clubs = {c for r in rows for c in r[1:3]}
            print(year, div, len(rows), 'matches', len(clubs), 'clubs', sum(r[4] is not None for r in rows), 'with shots',
                  '' if len(rows) == len(clubs) * (len(clubs) - 1) else 'NOT EVERY MATCH', flush=True)


def identity():
    if not os.environ.get('OPENBLAS_NUM_THREADS'):
        raise ValueError('Set OPENBLAS_NUM_THREADS')
    return {file: digest(ROOT / file) for file in CODE}


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def seal(folder, seasons, scored, prepared):
    """Add Elo and the bias limit, then hash everything the score will use. The limit comes from the same bytes as the hashes."""
    path = folder / 'elo.json'
    if not path.exists():
        write(path, {k: elo(seasons, scored, q) for k, q in ELO.items()})
    lock = folder / 'locked.json'
    if not lock.exists():
        sealed, hashes = load(folder, scored)
        uefa = frame(seasons, sealed, scored)[0]
        ours, _, sides = groups([r[1] for r in uefa])
        most = limit(np.array([r[3][0] for r in uefa])[ours], sides[:, ours], np.random.default_rng(SEED))
        write(lock, dict(files=hashes, prepared=prepared, bias=most))
    return digest(lock)


def names(scored):
    return ['elo.json', *(f'{y}.json' for y in scored)]


def read(path, expected=None):
    """What a file holds, from the same bytes that were checked."""
    body = path.read_bytes()
    if expected and sha256(body).hexdigest() != expected:
        raise ValueError(f'Changed file: {path.name}')
    return json.loads(body)


def load(folder, scored):
    """Every forecast with the hashes of the bytes it came from."""
    held = {n: (folder / n).read_bytes() for n in names(scored)}
    return {'elo' if n == 'elo.json' else int(n[:4]): json.loads(b) for n, b in held.items()}, {n: sha256(b).hexdigest() for n, b in held.items()}


def scorer():
    """The scoring code and the hash of the very bytes that run, never a cached copy."""
    path = ROOT / 'research' / 'scoring.py'
    body, module = path.read_bytes(), ModuleType('research.scoring')
    module.__package__ = 'research'
    return module, sha256(body).hexdigest(), lambda: exec(compile(body, str(path), 'exec'), module.__dict__)


def joined():
    """Club names and what the league files lack, with every score replaced by 0-0."""
    info = build(football(range(2000, 2019), blind=True), 2000, 2018, blind=True)[1]
    return info, dict(names=info['names'], gaps=gaps(SCORED))


def prepare(base, scored, rehearse):
    """Check every input, then open a folder named after their hash. A restart with other inputs gets another folder."""
    parts, start = [json.loads(contents(HOME / 'development.json'))], dict(code=identity(), scored=list(scored))
    if not rehearse:
        start |= dict(sources=sources(), list=digest(LIST), files={p.name: digest(p) for p in (league_file(y, d) for y in SCORED for d in NINE)})
        for token in (start['list'], fingerprint(start['sources'])):
            published(token)
        known = joined()[1]
        published(fingerprint(known))
        seasons, info = build(football(range(2000, 2019)), 2000, 2018)
        if info['names'] != known['names']:
            raise ValueError('The club names differ from the published ones')
        plain_rows = lambda rows: sorted(json.dumps(q) for q in rows)
        if any(plain_rows(seasons[int(y)]) != plain_rows(rows) for y, rows in parts[0].items()):
            raise ValueError('The development seasons changed')
        parts.append(json.loads(json.dumps({str(y): seasons[y] for y in SCORED})))
        check(Seasons(*parts), info['names'])
        start['moved'] = moved(info['names'])
    start['data'] = [digest(HOME / 'development.json'), *map(fingerprint, parts[1:])]
    folder = base / fingerprint(start)[:12]
    folder.mkdir(parents=True, exist_ok=True)
    for name, value in [('seasons.json', part) for part in parts[1:]] + [('prepared.json', start)]:
        if not (folder / name).exists():
            write(folder / name, value)
    return digest(folder / 'prepared.json')


def opened(base, name, token):
    """The folder whose file has this hash, what that file and the manifest say, and the data it was prepared with."""
    held = {p.parent: p.read_bytes() for p in base.glob(f'*/{name}')}
    folder = next((f for f, body in held.items() if sha256(body).hexdigest() == token), None)
    if folder is None:
        raise ValueError('No run has this hash')
    lock = json.loads(held[folder])
    start = read(folder / 'prepared.json', lock['prepared']) if name == 'locked.json' else lock
    paths = [HOME / 'development.json', *folder.glob('seasons.json')]
    if start['code'] != identity() or len(paths) != len(start['data']):
        raise ValueError('Changed code or data')
    return folder, lock, start, Seasons(*(read(p, expected) for p, expected in zip(paths, start['data'])))


def score(base, folder, seasons, scored, lock, start, rehearse):
    """Score the sealed forecasts. One process at a time for the whole test, whichever folder it opens."""
    with (base / 'scoring.lock').open('w') as hold:
        fcntl.flock(hold, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if any(base.glob('*/result.json')) and not rehearse:
            raise ValueError('Already scored')
        sealed, hashes = load(folder, scored)
        if hashes != lock['files']:
            raise ValueError('Changed forecasts')
        scoring, code, start_scoring = scorer()
        if not rehearse:
            published(code)
        start_scoring()
        report = scoring.judge(seasons, sealed, scored, lock['bias'], start.get('moved', ()))
        write(folder / 'result.json', report | dict(scoring=code))
    print(json.dumps(report, indent=1))
    if rehearse:
        scoring.reproduced(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['list', 'download', 'names', 'prepare', 'forecast', 'seal', 'score'])
    parser.add_argument('token', nargs='?', help='SHA-256 printed by prepare, or by seal before scoring, once EXPERIMENTS.md holds it')
    parser.add_argument('--year', type=int)
    parser.add_argument('--rehearse', action='store_true', help='2004/05 to 2011/12 instead, which needs no published hash')
    args = parser.parse_args()
    scored, base = (REHEARSED, HOME / 'rehearsal') if args.rehearse else (SCORED, HOME / 'test')
    if args.rehearse and args.step in ('list', 'download', 'names'):
        raise ValueError(f'{args.step} has no rehearsal')
    if args.step == 'list':
        rows = [['season', 'date', 'competition', 'home', 'away', 'home division', 'away division', 'ground', 'moved abroad', 'left out'], *fixtures()]
        if any(',' in str(v) for r in rows for v in r):
            raise ValueError('A name has a comma')
        LIST.write_text(''.join(','.join(map(str, r)) + '\n' for r in rows))
        print(len(rows) - 1, 'matches', digest(LIST))
        print(len(sources()), 'files held', fingerprint(sources()))
    elif args.step == 'download':
        published(digest(LIST))
        published(fingerprint(sources()))
        download()
    elif args.step == 'names':
        with once():
            published(digest(LIST))
            published(fingerprint(sources()))
            info, found = joined()
            known = json.loads(contents(HOME / 'development.json'))
        seen = {c for rows in known.values() for q in rows for c in q[3:5]}
        print(json.dumps({k: v for k, v in info.items() if k != 'names'}, indent=1))
        print('new Football-Data names', sorted(c for c in set(info['names'].values()) - seen if c[3] == ':' and c[:3].isupper()))
        NAMES.write_text(json.dumps(found, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
        print('missing', json.dumps(found['gaps'], indent=1, ensure_ascii=False))
        print(len(info['names']), 'names', fingerprint(found))
    elif args.step == 'prepare':
        with once():
            print(prepare(base, scored, args.rehearse))
    else:
        if not args.rehearse:
            published(args.token)
        folder, lock, start, seasons = opened(base, 'locked.json' if args.step == 'score' else 'prepared.json', args.token)
        if args.step == 'forecast':
            if args.year not in scored or (folder / 'locked.json').exists():
                raise ValueError('Not a season of this test, or already sealed')
            path = folder / f'{args.year}.json'
            if not path.exists():
                write(path, forecast(seasons, args.year))
            print(args.year, 'sealed', digest(path))
        elif args.step == 'seal':
            print(seal(folder, seasons, scored, args.token))
            print('bias limit', json.loads((folder / 'locked.json').read_text())['bias'])
            print('scoring code', digest(ROOT / 'research' / 'scoring.py'))
        else:
            score(base, folder, seasons, scored, lock, start, args.rehearse)


if __name__ == '__main__':
    main()
