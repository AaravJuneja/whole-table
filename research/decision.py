"""Paired forecast checks, including every single-match deletion and outcome substitution."""

import numpy as np


def scenarios(y):
    # Row zero is the original sample. Each subsequent row changes one match.
    index = np.r_[0, np.tile(np.arange(len(y)), 3)]
    outcome = np.r_[y[0], y, (y + 1) % 3, (y + 2) % 3]
    removed = np.r_[False, np.ones(len(y), bool), np.zeros(2 * len(y), bool)]
    return index, outcome, removed


def clustered(values, group, index, change, removed, mean):
    """Update the cluster sums and counts for one changed observation at a time."""
    _, labels = np.unique(group, return_inverse=True)
    counts = np.bincount(labels)
    sums = np.bincount(labels, weights=values)
    if len(counts) < 2 or counts.min() < 2:
        raise ValueError('Need at least two clusters each containing at least two matches')
    j = labels[index]
    before = sums[j] - counts[j] * mean
    after = before + change + removed * mean
    squared = sums @ sums - 2 * mean * (sums @ counts) + mean**2 * (counts @ counts)
    squared += after**2 - before**2
    return np.sqrt(np.maximum(0, squared) * len(counts) / (len(counts) - 1)) / (len(values) - removed)


def gains(delta, y, seasons, countries, cases, groups):
    index, outcome, removed = cases
    values = delta[np.arange(len(y)), y]
    change = np.where(removed, 0., delta[index, outcome]) - values[index]
    mean = (values.sum() + change) / (len(y) - removed)
    se = np.maximum.reduce([clustered(values, g, index, change, removed, mean) for g in groups])
    _, labels = np.unique(countries, return_inverse=True)
    counts = np.bincount(labels)
    totals = np.bincount(labels, weights=values)
    j = labels[index]
    equal = ((totals / counts).sum() - totals[j] / counts[j] + (totals[j] + change) / (counts[j] - removed)) / len(counts)
    omitted = {str(s): float(values[seasons != s].mean()) for s in np.unique(seasons)}
    passed = (mean >= .0005) & (mean > 2 * se)
    return passed, equal, dict(gain=float(mean[0]), se=float(se[0]), equal=float(equal[0]),
                               worst_gain=float(mean.min()), worst_margin=float((mean - 2 * se).min()),
                               leave_season_out=omitted)


def gaps(p, y, thirds, cases):
    index, outcome, removed = cases
    expected = p[:, 0] + .5 * p[:, 1]
    result = []
    for tier in ('top', 'middle'):
        member = (thirds == tier).astype(int)
        weight = member[:, 0] - member[:, 1]
        residual = (1 - y / 2 - expected) * weight
        change = np.where(removed, 0., (1 - outcome / 2 - expected[index]) * weight[index]) - residual[index]
        count = member.sum() - removed * member.sum(axis=1)[index]
        if count.min() <= 0:
            raise ValueError('Empty third')
        result.append(100 * (residual.sum() + change) / count)
    return np.array(result)


def evaluate(probabilities, y, thirds, seasons, divisions, countries):
    y, thirds, seasons, divisions, countries = map(np.asarray, (y, thirds, seasons, divisions, countries))
    if y.ndim != 1 or not len(y) or not np.isin(y, [0, 1, 2]).all() or y.dtype.kind not in 'iu':
        raise ValueError('Invalid outcomes')
    if thirds.shape != (len(y), 2) or not np.isin(thirds, ['top', 'middle', 'bottom']).all():
        raise ValueError('Invalid baseline thirds')
    if any(a.shape != y.shape for a in (seasons, divisions, countries)):
        raise ValueError('Unaligned metadata')
    for p in probabilities.values():
        if p.shape != (len(y), 3) or not np.all(p > 0) or not np.allclose(p.sum(1), 1, atol=1e-10, rtol=0):
            raise ValueError('Invalid forecast')
    cases = scenarios(y.astype(int))
    groups = [seasons] + [np.array([f'{s}:{g}' for s, g in zip(seasons, labels, strict=True)])
                          for labels in (divisions, countries)]
    logs = {name: np.log(p) for name, p in probabilities.items()}
    base = gaps(probabilities['base'], y, thirds, cases)
    results = {}
    eligible = []
    for name, p in probabilities.items():  # versions whose fit failed are absent
        if name == 'base':
            continue
        gain, equal, row = gains(logs[name] - logs['base'], y, seasons, countries, cases, groups)
        gap = gaps(p, y, thirds, cases)
        tests = {'gain': gain, 'countries': equal > 0, 'top': abs(gap[0]) < abs(base[0]),
                 'middle': abs(gap[1]) < abs(base[1])}
        nominal = np.logical_and.reduce(list(tests.values()))
        if name not in ('C', 'curve'):
            tests['curve'], _, row['over_curve'] = gains(logs[name] - logs['curve'], y, seasons, countries, cases, groups)
        passed = np.logical_and.reduce(list(tests.values()))
        n = len(y)
        row.update(gaps=gap[:, 0].tolist(), nominal_pass=bool(nominal[0]),
                   checks={k: bool(a[0]) for k, a in tests.items()},
                   failures_after_deletion=int((~passed[1:n+1]).sum()),
                   failures_after_substitution=int((~passed[n+1:]).sum()),
                   robust=bool(passed.all()))
        results[name] = row
        if row['robust'] and name not in ('C', 'curve'):
            eligible.append(name)
    # The order is fixed before confirmation. A tie in eligibility never depends on a sliver of log loss.
    chosen = next((v for v in ('clue', 'N') if v in eligible), None)
    if chosen is None and results['curve']['robust']:
        chosen = 'curve'
    return dict(matches=len(y), base_gaps=base[:, 0].tolist(), versions=results, candidate=chosen)
