"""Feature families of the offline baselines (paper Appendix A.4): F18, FAGENT and FV5.

Every input comes from the same time-gated views agents query (card, form, connections, released results) at the race's own
cutoff. Prices and expert ratings are never features.
"""

import math
from collections import Counter, defaultdict
from datetime import date

import numpy as np

from ..clock import cutoff, release
from ..data.connections import connections
from ..data.fields import CHA, CONNECTIONS, CONTEXT, CYB, KKA, KYI, LABELS, RACE, RESULT, RUN_DETAILS, RUNNER, TRAINING
from ..data.projection import number

HISTORY_START = '2017-01-01'  # first race counted in career, jockey, trainer and pedigree records
HISTORY_FIELDS = tuple(k for k in dict.fromkeys(RESULT + LABELS) if not k.endswith('_id'))
CARD_CATEGORIES = (
    *('surface', 'direction', 'course_layout', 'age_class', 'condition', 'weight_rule', 'grade'),
    *('course_variant', 'venue', 'grass_type', 'rolling', 'antifreeze'),
    *RACE,
)
RUNNER_CATEGORIES = ('draw', 'sex', 'blinkers', 'transport', 'class_drop', 'rest_reason', 'hoof_code')
TRAINING_CATEGORIES = (*CHA[:5], 'partner_effort', *CYB)
HISTORY_CATEGORIES = ('surface', 'going', 'venue', 'condition', 'grade', 'age_class', 'draw', *RUN_DETAILS)
COMPARED = ('distance', 'surface', 'condition', 'grade', 'going')  # today's race against a past start
RECENCY = 0.012  # per day


def ordinal(day):
    return date.fromisoformat(day).toordinal()


def numeric(value):
    return float(value) if isinstance(value, bool) else number(value)


def log1p(value):
    value = numeric(value)
    return math.log1p(value) if value is not None and value >= 0 else None


def category(value):
    if value is None:
        return ''
    return str(int(value)) if isinstance(value, (float, int)) and float(value).is_integer() else str(value)


def mean(values):
    valid = [float(v) for v in values if v is not None and math.isfinite(v)]
    return sum(valid) / len(valid) if valid else None


def weighted(values, weights):
    pairs = [(v, w) for v, w in zip(values, weights, strict=False) if v is not None and math.isfinite(v)]
    total = sum(w for _, w in pairs)
    return sum(v * w for v, w in pairs) / total if total > 0 else None


def smallest(values):
    return min((v for v in values if v is not None), default=None)


def win_rate(wins, starts):
    return (wins + 5) / (starts + 60)


def top3_rate(top3, starts):
    return (top3 + 15) / (starts + 60)


class Records:
    """Career records of horses, jockeys, trainers and pedigrees, each start counted from its publication time."""

    def __init__(self, source, origin, end, start=HISTORY_START):
        clock = cutoff(end)
        self.fields, self.horses, grouped = {}, defaultdict(list), defaultdict(list)
        rows = source.con.execute(
            "SELECT id,day,off_at,pre_at,review_at FROM races WHERE day>=? AND day<=? AND day<'2026-01-01' ORDER BY day,off_at,id",
            (start, end),
        ).fetchall()
        for row in rows:
            available = release(row['day']) if row['day'] >= origin else row['review_at']
            if row['pre_at'] > cutoff(row['day']) or available is None or available > clock:
                continue
            available, public = max(available, row['off_at']), source.token('race', row['id'])
            labels = source.objective_result(public, clock, origin)
            if labels is None:
                continue
            finishers = {
                r['number']: number(r['values'].get('finish'))
                for r in labels['records']
                if number(r['values'].get('abnormal')) not in (1, 2) and (number(r['values'].get('finish')) or 0) >= 1
            }
            self.fields[public] = (available, len(finishers))
            for runner in source.card(public, clock, origin)['runners']:
                finish = finishers.get(runner['number'])
                if finish is None:
                    continue
                percentile = (finish - 1) / max(1, len(finishers) - 1)
                if runner.get('horse_id'):
                    self.horses[runner['horse_id']].append((ordinal(row['day']), row['off_at'], available, finish, percentile))
                ids = {k: runner.get(k + '_id') for k in ('jockey', 'trainer')}
                ids.update({k: runner['facts'].get(k + '_id') for k in ('sire', 'damsire')})
                for kind, token in ids.items():
                    if token:
                        grouped[kind, token].append((available, int(finish == 1), int(finish <= 3)))
        for starts in self.horses.values():
            starts.sort()
        self.totals = {}
        for entity, starts in grouped.items():
            table = np.asarray(sorted(starts), dtype=np.int64)
            self.totals[entity] = (table[:, 0], np.cumsum(table[:, 1]), np.cumsum(table[:, 2]))

    def counts(self, kind, token, clock):
        """``(starts, wins, top3)`` published by ``clock``."""
        if (kind, token) not in self.totals:
            return 0, 0, 0
        times, wins, top3 = self.totals[kind, token]
        n = int(np.searchsorted(times, clock, side='right'))
        return (n, int(wins[n - 1]), int(top3[n - 1])) if n else (0, 0, 0)

    def starts(self, horse, day):
        return [s for s in self.horses.get(horse, ()) if s[0] < ordinal(day) and s[2] <= cutoff(day)]

    def percentile(self, public, finish, clock):
        """Finish as a share of the field: 0 for the winner, 1 for the last finisher."""
        available, finishers = self.fields.get(public, (math.inf, 0))
        return (finish - 1) / max(1, finishers - 1) if available <= clock and finish is not None and finish >= 1 else None


def f18(runner, day, records):
    """The 18 hand-built features; the last one flags a horse without a past start."""
    facts, training, clock = runner['facts'], runner['training'], cutoff(day)
    starts = records.starts(runner.get('horse_id'), day)
    finishes, n = [s[3] for s in starts], len(starts)
    rates = []
    for kind in ('jockey', 'trainer'):
        rides, wins, _ = records.counts(kind, runner.get(kind + '_id'), clock)
        rates.append(win_rate(wins, rides))
    return [
        log1p(facts.get('earned_prize')),
        log1p(facts.get('class_prize')),
        *(numeric(facts.get(k)) for k in ('carried_weight_tenths_kg', 'layoff_weeks', 'age_days', 'draw')),
        *(numeric(training.get(k)) for k in ('late_time', 'early_time')),
        numeric(facts.get('starts_since_stabling')),
        mean([s[4] for s in starts[-3:]]),
        min((s[4] for s in starts[-5:]), default=None),
        (sum(f == 1 for f in finishes) + 1) / (n + 10) if starts else None,
        (sum(f <= 3 for f in finishes) + 3) / (n + 10) if starts else None,
        math.log1p(n),
        log1p(ordinal(day) - starts[-1][0]) if starts else None,
        *rates,
        float(not starts),
    ]


def past_starts(card, starts, records, clock):
    """Numeric label fields of up to five past starts, with their change against today's race."""
    going = 'forecast_turf_going' if card['facts'].get('surface') == 1 else 'forecast_dirt_going'
    result = []
    for start in starts:
        raw = start['values']
        values = {k: numeric(raw.get(k)) for k in HISTORY_FIELDS}
        values['finish_percentile'] = records.percentile(start['race_id'], values.get('finish'), clock)
        values['days_since'] = card['day_index'] - start['day_index']
        for key in COMPARED:
            now, past = card['facts'].get(going if key == 'going' else key), raw.get(key)
            values[key + '_changed'] = float(now != past) if now is not None and past is not None else None
            a, b = numeric(now), numeric(past)
            values[key + '_delta'] = a - b if a is not None and b is not None else None
        result.append(values)
    return result


def fagent(facts, training, rates, past):
    """The agent-inspired family: recent, best and recency-weighted form, margins, race changes and connections."""
    recency = [math.exp(-RECENCY * v['days_since']) for v in past]
    row = {
        'carried_weight': numeric(facts.get('carried_weight_tenths_kg')),
        'draw': numeric(facts.get('draw')),
        'layoff_weeks': numeric(facts.get('layoff_weeks')),
        'log_earned_prize': log1p(facts.get('earned_prize')),
        'log_class_prize': log1p(facts.get('class_prize')),
        'age_days': numeric(facts.get('age_days')),
        'training_late': numeric(training.get('late_time')),
    }
    for key in (
        *('finish_percentile', 'margin_tenths_sec', 'corner4_rank', 'days_since', 'condition_delta', 'condition_changed'),
        *('grade_delta', 'grade_changed', 'surface_changed', 'distance_delta'),
    ):
        series = [v.get(key) for v in past]
        row[key + '.recent'] = series[0] if series else None
        row[key + '.best'] = smallest(series)
        row[key + '.two_start'] = weighted(series[:2], [0.65, 0.35])
        row[key + '.recency'] = weighted(series, recency)
    seconds = [v['margin_tenths_sec'] / 10 if v.get('margin_tenths_sec') is not None else None for v in past]
    for key, transform in (
        ('margin_seconds', lambda v: v),
        ('margin_log', lambda v: math.copysign(math.log1p(abs(v)), v)),
        ('margin_exp', lambda v: math.exp(-min(50, max(-50, v)))),
    ):
        series = [transform(v) if v is not None else None for v in seconds]
        row[key + '.recent'] = series[0] if series else None
        row[key + '.last3'] = mean(series[:3])
        row[key + '.two_start'] = weighted(series[:2], [0.65, 0.35])
        row[key + '.recency'] = weighted(series, recency)
    for kind in ('jockey', 'trainer'):
        starts, wins, top3 = (numeric(rates.get(f'{kind}_{field}')) or 0 for field in ('starts', 'wins', 'top3'))
        row[kind + '.win_rate'] = win_rate(wins, starts)
        row[kind + '.top3_rate'] = top3_rate(top3, starts)
        row[kind + '.log_starts'] = math.log1p(starts)
    return row


def fv5(card, runner, rates, starts, past, records, clock):
    """The broad factual family: ``(numeric, categorical)`` over every visible field."""
    facts, training, row, labels = runner['facts'], runner['training'], {}, {}
    for prefix, values, fields, categories in (
        ('card', card['facts'], CONTEXT + RACE, CARD_CATEGORIES),
        ('runner', facts, (*RUNNER, 'age_days', *KYI, *KKA), RUNNER_CATEGORIES),
        ('training', training, TRAINING + CHA + CYB, TRAINING_CATEGORIES),
    ):
        row.update({f'{prefix}.{k}': numeric(values.get(k)) for k in fields})
        labels.update({f'{prefix}.{k}': category(values.get(k)) for k in categories})
    row['runner.announced_cancelled'] = numeric(runner.get('announced_cancelled'))
    row.update({'connections.' + k: numeric(rates.get(k)) for k in CONNECTIONS})
    for kind in ('sire', 'damsire'):
        n, wins, top3 = records.counts(kind, facts.get(kind + '_id'), clock)
        row.update(
            {f'pedigree.{kind}.starts': n, f'pedigree.{kind}.win_rate': win_rate(wins, n), f'pedigree.{kind}.top3_rate': top3_rate(top3, n)}
        )
    derived = ('finish_percentile', 'days_since', *(k + suffix for k in COMPARED for suffix in ('_changed', '_delta')))
    for k in (1, 3, 5):
        recent = past[:k]
        row[f'form{k}.starts'] = len(recent)
        row.update({f'form{k}.{key}.mean': mean([v.get(key) for v in recent]) for key in HISTORY_FIELDS + derived})
        for key in ('finish_percentile', 'margin_tenths_sec', 'last3f_tenths_sec', 'corner4_rank'):
            row[f'form{k}.{key}.best'] = smallest([v.get(key) for v in recent])
        for key in HISTORY_CATEGORIES:
            seen = [category(s['values'].get(key)) for s in starts[:k] if s['values'].get(key) is not None]
            labels[f'form{k}.{key}.mode'] = Counter(seen).most_common(1)[0][0] if seen else ''
    furlongs = numeric(training.get('furlongs'))
    times = {k: numeric(training.get(k + '_time')) for k in ('early', 'middle', 'late')}
    row.update({f'training.{k}_per_furlong': t / furlongs if t is not None and furlongs else None for k, t in times.items()})
    both = times['late'] is not None and times['early'] is not None
    row['training.late_minus_early'] = times['late'] - times['early'] if both else None
    row['runner.log_earned_prize'], row['runner.log_class_prize'] = log1p(facts.get('earned_prize')), log1p(facts.get('class_prize'))
    return row, labels


def race_features(source, public, day, origin, records):
    """Runner numbers and the raw feature arrays of every family for one race."""
    clock = cutoff(day)
    card = source.card(public, clock, origin)
    form = {r['number']: r['starts'] for r in source.form(public, clock, origin, 5)['runners']}
    rates = {r['number']: r['values'] for r in connections(source, public, clock, origin)['runners']}
    rows = {'F18': [], 'FAGENT': [], 'FV5': [], 'categories': []}
    for runner in card['runners']:
        starts, rate = form[runner['number']], rates[runner['number']]
        past = past_starts(card, starts, records, clock)
        broad, labels = fv5(card, runner, rate, starts, past, records, clock)
        agent = fagent(runner['facts'], runner['training'], rate, past)
        rows['F18'].append(f18(runner, day, records))
        rows['FAGENT'].append([agent[k] for k in sorted(agent)])
        rows['FV5'].append([broad[k] for k in sorted(broad)])
        rows['categories'].append([labels[k] for k in sorted(labels)])
    arrays = {k: np.array(v, dtype=np.float64 if k == 'F18' else np.float32) for k, v in rows.items() if k != 'categories'}
    return [r['number'] for r in card['runners']], {**arrays, 'categories': np.array(rows['categories'], dtype=str)}


def standardise(x):
    """Within-race z-scores; missing values become 0, the race mean."""
    x = np.asarray(x, float)
    present = np.isfinite(x)
    count = np.maximum(present.sum(axis=0), 1)
    centred = np.where(present, x - np.where(present, x, 0).sum(axis=0) / count, 0)
    sd = np.sqrt((centred**2).sum(axis=0) / count)
    return centred / np.where(sd > 1e-12, sd, 1)


class Encoder:
    """Design matrix of one family; vocabulary and global scales come from the fitting races only."""

    def __init__(self, family, races, levels=16):
        self.family = family
        if family != 'FV5':
            return
        width = races[0].features['FV5'].shape[1]
        count, total, squares = np.zeros(width), np.zeros(width), np.zeros(width)
        seen = [Counter() for _ in range(races[0].features['categories'].shape[1])]
        for race in races:
            x = race.features['FV5'].astype(float)
            present = np.isfinite(x)
            count += present.sum(axis=0)
            total += np.where(present, x, 0).sum(axis=0)
            squares += np.where(present, x * x, 0).sum(axis=0)
            for j, counter in enumerate(seen):
                counter.update(v for v in race.features['categories'][:, j] if v)
        count = np.maximum(count, 1)
        self.mean = total / count
        self.sd = np.sqrt(np.maximum(squares / count - self.mean**2, 0))
        self.sd[self.sd < 1e-8] = 1
        common = [sorted(c.items(), key=lambda item: (-item[1], item[0]))[:levels] for c in seen]
        self.levels = [{value: i for i, (value, _) in enumerate(top)} for top in common]

    def __call__(self, race):
        x = race.features[self.family]
        if self.family == 'F18':
            return np.column_stack([standardise(x[:, :17]), x[:, 17] - x[:, 17].mean()]).astype(np.float32)
        if self.family == 'FAGENT':
            return np.column_stack([standardise(x), ~np.isfinite(x)]).astype(np.float32)
        present = np.isfinite(x)
        blocks = [np.where(present, (x - self.mean) / self.sd, 0), ~present, standardise(x)]
        for j, levels in enumerate(self.levels):  # one column per common level, then "other" and "missing"
            hot = np.zeros((len(x), len(levels) + 2))
            for i, value in enumerate(race.features['categories'][:, j]):
                hot[i, levels.get(value, len(levels)) if value else len(levels) + 1] = 1
            blocks.append(hot)
        return np.column_stack(blocks).astype(np.float32)
