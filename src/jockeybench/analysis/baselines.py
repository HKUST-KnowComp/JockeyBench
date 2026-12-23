"""The offline baselines and price references of the paper (Tables 2 and 6, Appendix A.4).

A conditional logit and a boosted-tree model are fitted on every reviewed race from 2018 up to the window, then scored on
the window's races exactly like an agent. Hyperparameters and calibration only ever see pre-window races.
"""

import multiprocessing
import os
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from sklearn.ensemble import HistGradientBoostingClassifier

from ..clock import cutoff, release
from ..config import Tariff
from ..data.source import Source
from ..scoring import outcome, score
from .features import Encoder, Records, race_features
from .statistics import clustered_mean

TRAIN_START = '2018-01-01'
FAMILIES = {'F18': 'logit', 'FAGENT': 'ensemble', 'FV5': 'ensemble'}  # the model Table 6 reports for each family
L2_GRID = (1.0, 10.0, 100.0)
TREE_GRID = (
    {'max_leaf_nodes': 15, 'l2_regularization': 1.0, 'max_iter': 120},
    {'max_leaf_nodes': 31, 'l2_regularization': 10.0, 'max_iter': 180},
)
LOGIT_OPTIONS = {'maxiter': 400, 'ftol': 1e-10, 'gtol': 1e-6}
TREE_SEED = 20260924
PRICES = {'expert': 'Expert forecast', 'pre_race': 'Pre-race market', 'closing': 'Closing market'}


@dataclass
class Race:
    public: str
    day: str
    off_at: int
    numbers: list
    features: dict
    rows: dict  # settlement of every runner; read for fitting targets and scoring only
    prices: dict

    def __post_init__(self):
        fact = outcome(self.rows)
        self.valid = fact['status'] == 'ok'
        self.active = np.array([n not in fact['scratches'] for n in self.numbers])
        self.target = np.array([n in fact['winners'] for n in self.numbers], float)[self.active] / max(1, len(fact['winners']))

    def score(self, logits):
        """The benchmark's score of a softmax forecast over every declared runner."""
        p = np.exp(logits - np.max(logits))
        return self.score_probabilities(p / p.sum())

    def score_probabilities(self, p):
        ranking = [self.numbers[i] for i in np.argsort(-p, kind='stable')]
        value = score({'ranking': ranking, 'probabilities': dict(zip(self.numbers, map(float, p), strict=True))}, self.rows, Tariff())
        return {k: value[k] for k in ('smoothed_log_gain', 'top1', 'top3_hits', 'top3_n')} if value['status'] == 'ok' else None


_worker = {}


def _start_worker(path, origin, records):
    _worker.update(source=Source(path, cache_mib=64), origin=origin, records=records)


def _extract(task):
    public, day, off_at = task
    source = _worker['source']
    numbers, features = race_features(source, public, day, _worker['origin'], _worker['records'])
    return Race(public, day, off_at, numbers, features, source.settlements(public), source.prices(public))


def load_races(config, train_start, workers):
    """``(training races, window races)`` with their features, in time order."""
    source = Source(config.source, cache_mib=64)
    try:
        schedule = source.schedule(config.start, config.end, config.smoke_days, config.races_per_day, config.schedule_mode)
        clock = cutoff(schedule[0]['day'])
        support = source.con.execute(
            'SELECT id,day,off_at,pre_at,review_at FROM races WHERE day>=? AND day<? ORDER BY day,off_at,id', (train_start, config.start)
        )
        train = [
            (source.token('race', r['id']), r['day'], r['off_at'])
            for r in support
            if r['pre_at'] <= cutoff(r['day']) and release(r['day']) < clock and r['review_at'] is not None and r['review_at'] <= clock
        ]
        off_at = lambda public: source.con.execute('SELECT off_at FROM races WHERE id=?', (source.raw_race(public),)).fetchone()[0]
        window = [(public, batch['day'], off_at(public)) for batch in schedule for public in batch['races']]
        records = Records(source, config.start, schedule[-1]['day'])
    finally:
        source.close()
    arguments = (config.source, config.start, records)
    with multiprocessing.get_context('spawn').Pool(workers, _start_worker, arguments) as pool:
        races = pool.map(_extract, train + window, chunksize=32)
    races.sort(key=lambda r: (r.day, r.off_at, r.public))
    return [r for r in races if r.day < config.start and r.valid], [r for r in races if r.day >= config.start]


def split(races):
    """Fitting, selection and calibration blocks: about 80/10/10 in time, cut at day boundaries."""
    days = sorted({r.day for r in races})
    if len(days) < 3:
        raise ValueError('The baselines need at least three training days')
    first = [next(i for i, r in enumerate(races) if r.day == day) for day in days]
    calibration = min(len(days) - 1, max(2, int(np.searchsorted(first, int(0.9 * len(races)), side='right') - 1)))
    selection = min(calibration - 1, max(1, int(np.searchsorted(first, int(0.8 * len(races)), side='right') - 1)))
    return races[: first[selection]], races[first[selection] : first[calibration]], races[first[calibration] :]


def _logit_loss(weights, x, target, sizes, l2):
    starts = np.r_[0, np.cumsum(sizes)[:-1]]
    logits = x @ weights
    logits = logits - np.repeat(np.maximum.reduceat(logits, starts), sizes)
    log_p = logits - np.repeat(np.log(np.add.reduceat(np.exp(logits), starts)), sizes)
    value = (-target @ log_p + 0.5 * l2 * (weights @ weights)) / len(sizes)
    return float(value), (x.T @ (np.exp(log_p) - target) + l2 * weights) / len(sizes)


def fit_logit(matrices, targets, l2):
    """Weights of a conditional logit over races; dead heats share the target."""
    x, y, sizes = np.concatenate(matrices).astype(float), np.concatenate(targets), np.array([len(m) for m in matrices])
    fit = minimize(_logit_loss, np.zeros(x.shape[1]), args=(x, y, sizes, l2), jac=True, method='L-BFGS-B', options=LOGIT_OPTIONS)
    return fit.x


def fit_trees(matrices, targets, parameters):
    """A runner-level winner classifier in which every race has the same total weight."""
    x, share = np.concatenate(matrices), np.concatenate(targets)
    weight = np.concatenate([np.full(len(y), 1 / len(y)) for y in targets])
    tied = np.flatnonzero((share > 0) & (share < 1))  # a dead-heat winner is split into a win and a loss
    x, label = np.concatenate([x, x[tied]]), np.r_[(share > 0).astype(int), np.zeros(len(tied), int)]
    lost = weight[tied] * (1 - share[tied])
    weight[tied] *= share[tied]
    model = HistGradientBoostingClassifier(
        **parameters, min_samples_leaf=20, learning_rate=0.08, early_stopping=False, random_state=TREE_SEED
    )
    return model.fit(x, label, sample_weight=np.r_[weight, lost])


def mean_gain(races, logits):
    return float(np.mean([s['smoothed_log_gain'] for s in (r.score(z) for r, z in zip(races, logits, strict=True)) if s]))


def design(encoder, races):
    return [encoder(r)[r.active] for r in races], [r.target for r in races]


def fit_family(family, train, window):
    """Window logits of the model the paper reports for this family, with its selected hyperparameters."""
    fitting, selection, calibration = split(train)
    encoder = Encoder(family, fitting)
    matrices, targets = design(encoder, fitting)
    held_out = [encoder(r) for r in selection]
    gains = {l2: mean_gain(selection, [x @ w for x in held_out]) for l2 in L2_GRID for w in [fit_logit(matrices, targets, l2)]}
    l2 = max(gains, key=gains.get)
    everything = Encoder(family, train)
    weights = fit_logit(*design(everything, train), l2)
    logits, info = [everything(r) @ weights for r in window], {'l2': l2}
    if FAMILIES[family] == 'logit':
        return logits, info

    def tree_gain(parameters):
        model = fit_trees(matrices, targets, parameters)
        return mean_gain(selection, [model.decision_function(x) for x in held_out])

    parameters = max(TREE_GRID, key=tree_gain)
    encoder = Encoder(family, fitting + selection)
    model = fit_trees(*design(encoder, fitting + selection), parameters)
    raw = [model.decision_function(encoder(r)) for r in calibration]
    loss = lambda log_t: -mean_gain(calibration, [z / np.exp(log_t) for z in raw])
    best = minimize_scalar(loss, bounds=(np.log(0.1), np.log(10)), method='bounded', options={'xatol': 1e-5})
    temperature = float(np.exp(best.x)) if best.fun <= loss(0.0) else 1.0
    trees = [model.decision_function(encoder(r)) / temperature for r in window]
    return [(a + b) / 2 for a, b in zip(logits, trees, strict=True)], {**info, 'trees': parameters, 'temperature': temperature}


def implied(race, name, power=1.0):
    """Overround-free win probabilities from one set of odds, or ``None`` when a starter has no price."""
    odds = np.array([race.prices[n][name] or np.nan for n in race.numbers], float)
    if not race.valid or not np.isfinite(odds[race.active]).all():
        return None
    p = np.zeros(len(odds))
    p[race.active] = odds[race.active] ** -power
    return p / p.sum()


def fit_expert_power(train):
    """The exponent that calibrates the evening-before expert odds on pre-window races."""
    usable = [r for r in train if implied(r, 'expert') is not None]
    loss = lambda power: -float(np.mean([r.score_probabilities(implied(r, 'expert', power))['smoothed_log_gain'] for r in usable]))
    return float(minimize_scalar(loss, bounds=(0.05, 5.0), method='bounded', options={'xatol': 1e-5}).x)


def summarise(window, scores):
    days = defaultdict(list)
    for race, value in zip(window, scores, strict=True):
        if value:
            days[race.day].append(value)
    rows = [v for day in days.values() for v in day]
    gain = clustered_mean([(len(v), sum(s['smoothed_log_gain'] for s in v) / len(v)) for v in days.values()])
    return {
        'races': len(rows),
        'log_gain': gain['mean'],
        'log_gain_se': gain['se'],
        'top1_pct': 100 * sum(s['top1'] for s in rows) / len(rows),
        'top3_pct': 100 * sum(s['top3_hits'] for s in rows) / sum(s['top3_n'] for s in rows),
    }


def run(config, families=tuple(FAMILIES), *, train_start=TRAIN_START, workers=None, progress=lambda text: None):
    """Fit and score the requested families and the three price references on ``config``'s window."""
    progress('extracting features')
    train, window = load_races(config, train_start, workers or max(1, (os.cpu_count() or 2) - 1))
    result = {'training_races': len(train), 'window_races': len(window), 'baselines': {}, 'prices': {}}
    for family in families:
        progress(f'fitting {family} on {len(train)} races')
        logits, info = fit_family(family, train, window)
        scores = [race.score(z) for race, z in zip(window, logits, strict=True)]
        result['baselines'][family] = {'model': FAMILIES[family], **summarise(window, scores), **info}
    for name, label in PRICES.items():
        power = fit_expert_power(train) if name == 'expert' else 1.0
        forecasts = [implied(race, name, power) for race in window]
        scores = [race.score_probabilities(p) if p is not None else None for race, p in zip(window, forecasts, strict=True)]
        result['prices'][label] = {**summarise(window, scores), 'power': power}
    return result
