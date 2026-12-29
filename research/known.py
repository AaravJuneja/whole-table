"""Known-answer checks for the league comparison: invented results on a real schedule, then the whole method on them.

`invent` draws a world season by season, because `clue` reads the results so far. `figures` is the comparison itself.
"""

from functools import partial

import numpy as np
from scipy import sparse
from scipy.optimize import minimize
from scipy.sparse.linalg import splu, spsolve
from scipy.special import expit

from model.strength import centered_gradient
from .domestic import Domestic, conditional, fit
from .europe import Europe, learn_spreads


ELO = 400 / np.log(10)
MEMBERS = 8


def members(rows):
    found = {}
    for f, *_ in rows:
        for club, division in ((f.home, f.home_division), (f.away, f.away_division)):
            if division and found.setdefault((f.season, club), division) != division:
                raise ValueError(f'{club} is in two divisions in {f.season}')
    return found


def roster_figures(club, home, threshold, sizes):
    """Expected share of points of each division against all of them equally, home and away averaged. `club` is draws by clubs."""
    if min(sizes) < 2:
        raise ValueError('Every division needs at least two clubs')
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


def figures(rows, ours, tiers, rng, start=None, curvature=None, countries=True, draws=2000, cover=None, *, fast=False, points=MEMBERS):
    """Fit everything and return draws of each division's share and mean strength in Elo points, then the settings and spreads."""
    year = max(f.season for f, *_ in rows)
    inside = [r for r in rows if r[0].competition in ours or not (r[0].home_division and r[0].competition == r[0].home_division == r[0].away_division)]
    narrow = [(own(f, ours), g, s) for f, g, s in inside]
    x = settings(Domestic(narrow, [], members(narrow), year, tiers, 'clue'), start, curvature, fast=fast)
    share, means, spreads = compare(rows, ours, tiers, x, rng, countries, draws, cover=cover, fast=fast, points=points)
    return share, means, x, spreads


def compare(rows, ours, tiers, x, rng, countries=True, draws=2000, spreads=None, effect=None, cover=None, *, fast=False, points=MEMBERS):
    """The same at given settings. Reported claims must also hold with a larger `effect`, and `spreads` saves learning them again.

    With `cover`, the covariance of the settings, the draws come from fits at `points` settings around `x` in opposite pairs."""
    year = max(f.season for f, *_ in rows)
    membership = members(rows)
    net = Europe(rows, [], membership, year, tiers, countries=countries, effect=effect)
    learn, solve = learn_spreads, conditional
    if fast:
        from . import fast_forecasts
        learn = fast_forecasts.learn_spreads
        solve = partial(fast_forecasts.factorized_conditional, ordering=fast_forecasts.Ordering())
    net.spreads = learn(rows, membership, year, tiers, x, countries) if spreads is None else dict(spreads)
    a, sizes = places(net, ours)
    design = sparse.csr_matrix(a) if fast else None
    tried = [x]
    if cover is not None:
        half = rng.standard_normal((points // 2, len(x))) @ np.linalg.cholesky(cover).T
        tried = x + np.concatenate([half, -half])
    state, parts = solve(net, x)[0] if cover is not None else None, []
    for point in tried:
        if fast:
            found, _, _, factor = solve(net, point, state)
            spread = factor.projected_covariance(design)
        else:
            found, precision, _ = solve(net, point, state)
            spread = a @ splu(precision.tocsc()).solve(a.T)
        parts.append(rng.multivariate_normal(a @ found, (spread + spread.T) / 2, draws // len(tried), method='cholesky'))
    sample = np.concatenate(parts)
    ends = np.cumsum([0, *sizes])
    means = np.stack([sample[:, ends[i]:ends[i+1]].mean(1) for i in range(len(sizes))], 1) * ELO
    return roster_figures(sample[:, :-2], sample[:, -2], np.maximum(sample[:, -1], 1e-6), sizes), means, net.spreads


def verdict(*samples):
    """Ranges of the shares and their gaps, and how often each division is ahead, that hold for every one of the samples.

    The samples are draws of the shares at different UEFA effects: the lowest lower end, the highest upper end and the lowest frequency count."""
    ends = lambda v: np.quantile(v, (.05, .95), axis=0)
    widest = lambda found: np.stack([np.min([f[0] for f in found], 0), np.max([f[1] for f in found], 0)])
    return dict(share=widest([ends(s) for s in samples]), gap=widest([ends(s[:, :, None] - s[:, None]) for s in samples]),
                ahead=np.min([(s[:, :, None] > s[:, None]).mean(0) for s in samples], 0))


def own(f, ours):
    """The fixture as the narrow network sees it: clubs outside our divisions have none."""
    keep = lambda d: d if d in ours else ''
    return type(f)(f.season, f.day, f.competition, f.stage, f.home, f.away, keep(f.home_division), keep(f.away_division), f.venue, f.phase)


def settings(net, start=None, curvature=None, *, fast=False):
    """The July settings in standard units. A known starting point and curvature shorten the search, not the stopping rule."""
    if start is None:
        return fit(net)[2]
    solve = conditional
    if fast:
        from . import fast_forecasts
        solve = partial(fast_forecasts.conditional, ordering=fast_forecasts.Ordering())
    state, x = None, np.array(start)

    def cost(x):
        nonlocal state
        state, _, value = solve(net, x, state)
        return .5 * x @ x - value

    def slope(x):
        return centered_gradient(cost, x, step=.05)

    for _ in range(4):
        options = {'gtol': .2, 'maxiter': 18} | ({} if curvature is None else {'hess_inv0': curvature})
        found = minimize(cost, x, jac=slope, method='BFGS', options=options)
        x = found.x
        if np.isfinite(found.fun) and abs(found.jac).max() <= .5:
            return x
    # Where one setting is far more sensitive than the rest, the line search can stall just short of the rule.
    # Newton steps polish the stalled fit. A small rise in cost is possible because the slope is measured
    # with a finite step. Limit the total move as well as the cost rise so this remains a local correction.
    def curvature_root(x):
        bend = np.array([slope(x + d) - slope(x - d) for d in .01 * np.eye(len(x))]) / .02
        root = np.linalg.cholesky((bend + bend.T) / 2)  # checks estimated curvature at the stencil's scale
        if not np.isfinite(root).all():
            raise ArithmeticError('Fit failed the curvature check')
        return root

    stalled = x
    root, cost_at_stall = curvature_root(x), cost(x)
    for _ in range(4):
        x = x - np.linalg.solve(root.T, np.linalg.solve(root, slope(x)))
        if not abs(x - stalled).max() <= .25:  # a quarter of a prior standard deviation per setting
            break
        value = cost(x)
        if not (np.isfinite([value, cost_at_stall]).all() and value <= cost_at_stall + .01):
            break
        root = curvature_root(x)
        if abs(slope(x)).max() <= .5:
            return x
    raise ArithmeticError('Fit failed the gradient check')


def margins(gap, lines, u):
    """Capped home margins. `lines` are the thresholds for winning by at least 1, 2 and 3 goals, `u` uniform numbers."""
    up = sum((u < expit(gap - t)).astype(int) for t in lines)
    return up - sum((1 - u < expit(-gap - t)).astype(int) for t in lines)


def invent(rows, ours, tiers, x, spreads, rng, change=None, centers=None, level=None):
    """Replace every result and shot ratio. Returns the invented rows and the true shares and mean strengths.

    `centers` maps ('home' or 'threshold', country or 'UEFA') to a typical real value, used instead of the prior's.
    `level` is the spread of first-season division strengths, in Elo points. The prior alone gives gaps far wider than real ones.
    The method being checked is told neither.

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
            while k[0] in ('threshold', 'step') and noise[k] < -3:  # the model keeps these above zero
                noise[k] = rng.standard_normal()
        if change:
            change(net, noise, fresh, x)
        a, mean, scale = net.prior(x)
        for k, value in (centers or {}).items():
            if k in net.index:
                mean[net.index[k]] = value
                scale[net.index[k]] = .05
        for k, i in net.index.items():
            if level is not None and k[0] == 'division' and k[1] == net.first_season:
                scale[i] = level / ELO
        order = np.array([noise[k] for k in net.index])
        state = spsolve(a.tocsc(), mean + scale * order)
        if state[net.positive].min() <= 0:
            raise ArithmeticError('A threshold fell to zero')
        h, first = net.settings(x), len(done)
        b, sigma, d = np.exp(h[7]), np.exp(h[8]), h[9]
        gap, line = net.design[first:] @ state, state[net.threshold_index[first:]]
        seen = np.array([s is not None for _, _, s in now])
        error = sigma * rng.standard_normal(len(now))
        shot = b * gap + net.extra[first:] @ state + error
        gap = gap + d * error
        lines = [line, line + state[net.index['step', 2]], line + state[net.index['step', 2]] + state[net.index['step', 3]]]
        u = rng.random(len(now))
        done += [(f, int(m), float(s) if k else None) for (f, *_), m, s, k in zip(now, margins(gap, lines, u), shot, seen, strict=True)]
    a, sizes = places(net, ours)
    truth = (a @ state)[None]
    ends = np.cumsum([0, *sizes])
    means = np.array([truth[0, ends[i]:ends[i+1]].mean() for i in range(len(sizes))]) * ELO
    return done, roster_figures(truth[:, :-2], truth[:, -2], truth[:, -1], sizes)[0], means
