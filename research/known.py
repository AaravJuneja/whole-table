"""Known-answer checks for the league comparison: invented results on a real schedule, then the whole method on them.

`invent` draws a world season by season, because `clue` reads the results so far. `figures` is the comparison itself.
"""

import numpy as np
from scipy.optimize import minimize
from scipy.sparse.linalg import splu, spsolve
from scipy.special import expit

from model.strength import centered_gradient
from .domestic import Domestic, conditional, fit
from .europe import Europe, learn_spreads


ELO = 400 / np.log(10)


def members(rows):
    found = {}
    for f, *_ in rows:
        for club, division in ((f.home, f.home_division), (f.away, f.away_division)):
            if division and found.setdefault((f.season, club), division) != division:
                raise ValueError(f'{club} is in two divisions in {f.season}')
    return found


def roster_figures(club, home, threshold, sizes):
    """Expected share of points of each division against all nine equally, home and away averaged. `club` is draws by clubs."""
    ends = np.cumsum([0, *sizes])
    weight = np.concatenate([np.full(n, 1 / n) for n in sizes])
    out = np.empty((len(club), len(sizes)))
    for k, s in enumerate(club):
        gap = s[:, None] - s[None]
        at, away = gap + home[k], gap - home[k]
        share = .25 * (2 + expit(at - threshold[k]) - expit(-at - threshold[k]) + expit(away - threshold[k]) - expit(-away - threshold[k]))
        for i in range(len(sizes)):
            own = slice(ends[i], ends[i+1])
            block = share[own]
            total = np.array([block[:, ends[j]:ends[j+1]].sum(1) / (sizes[j] - (i == j)) - (.5 / (sizes[j] - 1) if i == j else 0)
                              for j in range(len(sizes))])
            out[k, i] = total.mean(0) @ weight[own]
    return out


def places(net, divisions):
    """Matrix from the model's states to season-average club strengths, then UEFA home advantage and draw threshold."""
    clubs = [(d, c) for d in divisions for c in sorted(net.rosters[d])]
    a = np.zeros((len(clubs) + 2, len(net.index)))
    for i, (_, c) in enumerate(clubs):
        a[i, net.index['club', net.final_season, c]] = 1
        a[i, net.index['drift', net.final_season, c]] = .5
    a[-2, net.index['home', 'UEFA']] = a[-1, net.index['threshold', 'UEFA']] = 1
    return a, [sum(d == e for e, _ in clubs) for d in divisions]


def figures(rows, ours, tiers, rng, start=None, curvature=None, countries=True, draws=2000):
    """Fit everything and return draws of each division's share and mean strength in Elo points."""
    year = max(f.season for f, *_ in rows)
    inside = [r for r in rows if r[0].competition in ours or not (r[0].home_division and r[0].competition == r[0].home_division == r[0].away_division)]
    narrow = [(own(f, ours), g, s) for f, g, s in inside]
    x = settings(Domestic(narrow, [], members(narrow), year, tiers, 'clue'), start, curvature)
    net = Europe(rows, [], members(rows), year, tiers, countries=countries)
    learn_spreads(net, x)
    state, precision, _ = conditional(net, x)
    a, sizes = places(net, ours)
    cover = a @ splu(precision.tocsc()).solve(a.T)
    sample = rng.multivariate_normal(a @ state, (cover + cover.T) / 2, draws, method='cholesky')
    ends = np.cumsum([0, *sizes])
    means = np.stack([sample[:, ends[i]:ends[i+1]].mean(1) for i in range(len(sizes))], 1) * ELO
    return roster_figures(sample[:, :-2], sample[:, -2], np.maximum(sample[:, -1], 1e-6), sizes), means, x, net.spreads


def own(f, ours):
    """The fixture as the narrow network sees it: clubs outside our divisions have none."""
    keep = lambda d: d if d in ours else ''
    return type(f)(f.season, f.day, f.competition, f.stage, f.home, f.away, keep(f.home_division), keep(f.away_division), f.venue, f.phase)


def settings(net, start=None, curvature=None):
    """The July settings in standard units. A known starting point and curvature shorten the search, not the stopping rule."""
    if start is None:
        return fit(net)[2]
    state, x = None, np.array(start)

    def cost(x):
        nonlocal state
        state, _, value = conditional(net, x, state)
        return .5 * x @ x - value

    for _ in range(4):
        options = {'gtol': .2, 'maxiter': 18} | ({} if curvature is None else {'hess_inv0': curvature})
        found = minimize(cost, x, jac=lambda v: centered_gradient(cost, v, step=.05), method='BFGS', options=options)
        x = found.x
        if np.isfinite(found.fun) and abs(found.jac).max() <= .5:
            return x
    raise ArithmeticError('Fit failed the gradient check')


def invent(rows, ours, tiers, x, spreads, rng, change=None):
    """Replace every result and shot ratio. Returns the invented rows and the true shares and mean strengths.

    `change(net, noise, fresh, x)` may edit the random numbers of the states that first appear this season.
    UEFA effects of clubs and countries shape the results but are not part of the truth."""
    noise, done, years = {}, [], sorted({f.season for f, *_ in rows})
    for year in years:
        now = [r for r in rows if r[0].season == year]
        blank = [(f, 0, None if s is None else 0.) for f, _, s in now]
        net = Europe(done + blank, [], members(done + blank), year, tiers, spreads)
        fresh = [k for k in net.index if k not in noise]
        for k in fresh:
            noise[k] = rng.standard_normal()
        if change:
            change(net, noise, fresh, x)
        a, mean, scale = net.prior(x)
        order = np.array([noise[k] for k in net.index])
        state = spsolve(a.tocsc(), mean + scale * order)
        for i in net.positive:
            state[i] = max(state[i], .05)
        h, first = net.settings(x), len(done)
        b, sigma, d = np.exp(h[7]), np.exp(h[8]), h[9]
        gap, line = net.design[first:] @ state, state[net.threshold_index[first:]]
        seen = np.array([s is not None for _, _, s in now])
        error = sigma * rng.standard_normal(len(now))
        shot = b * gap + net.extra[first:] @ state + error
        gap = gap + d * error
        steps = [line, line + state[net.index['step', 2]], line + state[net.index['step', 2]] + state[net.index['step', 3]]]
        u = rng.random(len(now))
        up = sum((u < expit(gap - t)).astype(int) for t in steps)
        down = sum((1 - u < expit(-gap - t)).astype(int) for t in steps)
        done += [(f, int(m), float(s) if k else None) for (f, *_), m, s, k in zip(now, up - down, shot, seen, strict=True)]
    a, sizes = places(net, ours)
    truth = (a @ state)[None]
    ends = np.cumsum([0, *sizes])
    means = np.array([truth[0, ends[i]:ends[i+1]].mean() for i in range(len(sizes))]) * ELO
    return done, roster_figures(truth[:, :-2], truth[:, -2], truth[:, -1], sizes)[0], means
