"""Inference of the paper (Appendix A.5.6): day-clustered standard errors and Holm's step-down correction."""

import math
from collections import defaultdict

from scipy import stats


def clustered_mean(day_means):
    """Race-weighted mean of ``[(races, mean)]`` over days, its day-clustered SE and the two-sided t(g - 1) p-value.

    A contrast that is exactly zero on every day has SE 0 and p = 1.
    """
    days = [(n, value) for n, value in day_means if n]
    total, g = sum(n for n, _ in days), len(days)
    mean = sum(n * value for n, value in days) / total
    if g < 2:
        return {'mean': mean, 'se': None, 'p': None, 'races': total, 'days': g}
    se = math.sqrt(g / (g - 1) * sum((n * (value - mean)) ** 2 for n, value in days)) / total
    p = float(2 * stats.t.sf(abs(mean / se), g - 1)) if se else (1.0 if mean == 0 else 0.0)
    return {'mean': mean, 'se': se, 'p': p, 'races': total, 'days': g}


def paired_contrast(pairs):
    """Reflect minus Frozen over repeated pairs of runs.

    ``pairs`` holds ``(reflect, frozen)`` with each run a dict ``day -> (races, mean log gain)``. Differences are averaged
    over the pairs within a day first, so repeats never count as extra days.
    """
    differences, races = defaultdict(list), {}
    for reflect, frozen in pairs:
        if reflect.keys() != frozen.keys():
            raise ValueError('Paired runs must cover the same days')
        for day, (n, value) in reflect.items():
            if frozen[day][0] != n or races.setdefault(day, n) != n:
                raise ValueError('Paired runs must cover the same races')
            differences[day].append(value - frozen[day][1])
    return clustered_mean([(races[day], sum(v) / len(v)) for day, v in sorted(differences.items())])


def holm(p_values):
    """Holm-adjusted p-values, in the order given."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted, running = [0.0] * len(p_values), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p_values) - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted
