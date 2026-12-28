"""Scoring of the sealed forecasts. It isn't part of the code the forecasts are bound to, so an error here can be fixed without touching them.

`score` refuses to run until EXPERIMENTS.md holds the hash of this file.
"""

from collections import defaultdict
from itertools import product

import numpy as np
from scipy.stats import t as student

from . import sealed as run


RULE = [('every', 'elo', .005, 0.), ('every', 'base', .0025, 0.), ('ours', 'elo', 0., -.005), ('ours', 'base', 0., -.005),
        ('direct', 'elo', None, -.01), ('direct', 'base', None, -.01)]
# The published table on 2004/05 to 2011/12: matches, then loss of the candidate, `base` and both Elos. Then points minus forecast by thirds.
DEVELOPMENT = dict(every=(4813, .9199, .9275, .9345, .9445), ours=(2526, .9267, .9360, .9429, .9370), direct=(862, .9781, .9906, 1.0007, .9906))
THIRDS = dict(strong=-.15, middle=-.26, weak=.46)


def bound(values):
    """Mean of the season values and its one-sided 95% lower bound."""
    half = student.ppf(.95, len(values) - 1) * np.std(values, ddof=1) / len(values)**.5
    return float(np.mean(values)), float(np.mean(values) - half), float(np.mean(values) + half)


def by_season(gaps, year):
    """The same largest sum with whole seasons as units: the share of all sign changes of the seasons that give one at least as large."""
    total = np.stack([gaps[:, year == s].sum(1) for s in np.unique(year)], 1)
    size = np.sqrt((total**2).sum(1, keepdims=True))
    total = total / np.where(size > 0, size, 1)
    signs = np.array(list(product((1, -1), repeat=total.shape[1])))
    largest = abs(total @ signs.T).max(0)
    return float((largest >= largest[0] - 1e-9).mean())


def holds(mean, low, least, floor):
    return bool(low > floor and (least is None or (mean >= least if least else mean > 0)))


def reproduced(report):
    """The rehearsal must give the published development table, up to fits that stop at slightly different points."""
    for name, (count, *losses) in DEVELOPMENT.items():
        found = [report['loss'][name][n] for n in ('clue', 'base', 'elo every', 'elo ours')]
        if report['matches'][name] != count or abs(np.subtract(found, losses)).max() > .0004:
            raise ValueError(f'The development table differs for {name}: {report["matches"][name]} matches, {found}')
    if any(abs(report['thirds']['weekly'][n][0] - v) > .1 for n, v in THIRDS.items()) or not report['passed']:
        raise ValueError(f'The development checks differ: {report["thirds"]["weekly"]}')


def judge(seasons, sealed, scored, most, moved=()):
    """The published conditions. `most` is the sealed bias limit, `moved` the keys of matches played in another country."""
    uefa, domestic = run.frame(seasons, sealed, scored)
    year, y = np.array([r[0] for r in uefa]), np.array([r[2] for r in uefa])
    p = dict(zip(('clue', 'base', 'july', 'narrow', 'elo every', 'elo ours'), np.array([r[3] for r in uefa]).transpose(1, 0, 2), strict=True))
    loss = {n: -np.log(q[np.arange(len(y)), y]) for n, q in p.items()}
    ours, direct, sides = run.groups([r[1] for r in uefa])
    sets, stay = dict(every=np.ones(len(y), bool), ours=ours, direct=direct), np.array(['|'.join(map(str, r[1].key)) not in moved for r in uefa])
    report = dict(matches={n: int(w.sum()) for n, w in sets.items()}, loss={n: {k: float(v[w].mean()) for k, v in loss.items()} for n, w in sets.items()}, conditions=[])
    for name, opponent, least, floor in RULE:
        other = 'base' if opponent == 'base' else 'elo every' if name == 'every' else 'elo ours'
        lead = loss[other] - loss['clue']
        by = [float(lead[sets[name] & (year == s)].mean()) for s in scored]
        mean, low, _ = bound(by)
        report['conditions'].append(dict(matches=name, opponent=other, lead=mean, bound=low, seasons=by, least=least, floor=floor,
                                         unmoved=float(np.mean([lead[sets[name] & stay & (year == s)].mean() for s in scored])),
                                         without=[float(np.mean(by[:i] + by[i+1:])) for i in range(len(by))],
                                         passed=holds(mean, low, least, floor)))
    gaps = run.bias(p['clue'][ours], sides[:, ours])(y[ours])
    total = gaps.sum(1)
    report['bias'] = dict(gaps=dict(zip((*run.TOP, 'draws'), total.tolist(), strict=True)), limit=most, passed=bool(abs(total).max() < most),
                          seasons=by_season(gaps, year[ours]))
    report['thirds'] = {n: thirds(sealed, domestic, scored, i) for i, n in ((0, 'weekly'), (2, 'july'))}
    report['passed'] = (all(c['passed'] for c in report['conditions']) and report['bias']['passed']
                        and all(-2 < low and high < 2 for _, low, high in report['thirds']['weekly'].values()))
    return report


def thirds(sealed, domestic, scored, column):
    """Points minus forecast per match, in percentage points, of the clubs ranked strong, middle and weak on 1 July."""
    total = defaultdict(list)
    for year, f, y, p in domestic:
        gap = 100 * (1 - y / 2 - p[column][0] - .5 * p[column][1])
        for club, sign in ((f.home, 1), (f.away, -1)):
            total[sealed[year]['thirds'][club], year].append(sign * gap)
    return {n: bound([np.mean(total[k, s]) for s in scored]) for k, n in enumerate(('strong', 'middle', 'weak'))}
