"""Retrospective WIN settlement of sealed forecasts at official dividends (paper Appendix A.5.3-A.5.5).

No bet was ever placed. Stakes use the last pre-race quote (TYB); payouts use the official dividend, takeout included.
"""

import math
from dataclasses import dataclass
from fractions import Fraction
from itertools import groupby
from pathlib import Path

from ..data.projection import number
from ..errors import Rejected
from ..scoring import outcome
from ..storage import read_checkpoint

TICKET = 100  # JPY
BANKROLL = 100_000
KELLY_CAP = Fraction(1, 100)  # of the day-start bankroll, per race
RACES_PER_YEAR = 3454  # JRA races in 2024, for the annualised Sharpe ratio


@dataclass(frozen=True)
class Forecast:
    """A sealed forecast joined with its race's prices and result."""

    race: str
    day: str
    ranking: tuple
    probabilities: dict
    quotes: dict  # runner -> last pre-race decimal odds, or None
    dividends: dict  # winner -> JPY per 100 staked
    scratched: frozenset

    def pick(self, promote):
        """The top-ranked runner; ``promote`` skips scratched runners instead of refunding them."""
        return next(n for n in self.ranking if not (promote and n in self.scratched))

    def payout(self, runner):
        """JPY returned per 100 staked: the dividend, a refund, or nothing."""
        return TICKET if runner in self.scratched else self.dividends.get(runner, 0)


def load_forecasts(root, run_id, source):
    """The sealed forecasts of a completed run of either workflow, in schedule order."""
    base = Path(root) / run_id
    if (base / 'checkpoint.json.gz').is_file():
        paths = [base / 'checkpoint.json.gz']
    else:
        paths = sorted((base / 'runs').glob('PAR-*/checkpoint.json.gz'))  # LLM-as-policy keeps one checkpoint per race
    if not paths:
        raise Rejected(f'No checkpoint found for run {run_id}')
    return [forecast for path in paths for forecast in forecasts(read_checkpoint(path), source)]


def forecasts(state, source):
    result = []
    for batch in state['schedule']:
        for race in batch['races']:
            if race not in state['submissions']:
                raise Rejected('Settlement needs a completed run')
            prediction = state['submissions'][race]['prediction']
            rows = source.settlements(race)
            fact = outcome(rows)
            if fact['status'] != 'ok':
                continue
            dividends = {n: number(rows[n].get('win_payout_yen')) for n in fact['winners']}
            if not all(dividends.values()):
                raise Rejected('An official WIN dividend is missing')
            result.append(
                Forecast(
                    race=race,
                    day=batch['day'],
                    ranking=tuple(prediction['ranking']),
                    probabilities=prediction['probabilities'],
                    quotes={n: price['pre_race'] for n, price in source.prices(race).items()},
                    dividends=dividends,
                    scratched=frozenset(fact['scratches']),
                )
            )
    return result


def flat_win(forecasts, *, promote=True):
    """Per-race profit of one JPY 100 WIN ticket on every top pick.

    A scratched top pick is replaced by the next starter (Tables 2 and 12), or refunded with ``promote=False`` (Table 13).
    """
    return [f.payout(f.pick(promote)) - TICKET for f in forecasts]


def kelly_fraction(probability, odds):
    """The bankroll share of a WIN bet: Kelly's fraction capped at 1%, exact in rationals."""
    if odds is None or odds <= 1:
        return Fraction(0)
    p, o = Fraction(str(probability)), Fraction(str(odds))
    return min(max(Fraction(0), (p * o - 1) / (o - 1)), KELLY_CAP)


def capped_kelly(forecasts, bankroll=BANKROLL):
    """Per-race profit when a compounding bankroll backs each original top pick with a positive edge.

    Stakes are fractions of the day-start bankroll, floored to whole tickets; a day settles at its close.
    """
    capital, profits = Fraction(bankroll), []
    for _, races in groupby(forecasts, key=lambda f: f.day):
        start, cash = capital, capital
        for f in races:
            runner = f.pick(promote=False)
            wanted = min(start * kelly_fraction(f.probabilities[runner], f.quotes.get(runner)), cash)
            stake = int(wanted // TICKET) * TICKET
            cash -= stake
            profit = Fraction(stake * f.payout(runner), TICKET) - stake
            capital += profit
            profits.append(float(profit))
    return profits


def risk(profits):
    """Total, maximum drawdown and annualised P&L Sharpe ratio of a chronological per-race profit series."""
    n, total = len(profits), sum(profits)
    mean = total / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in profits) / (n - 1)) if n > 1 else 0.0
    peak = level = drawdown = 0.0
    for x in profits:
        level += x
        peak = max(peak, level)
        drawdown = max(drawdown, peak - level)
    return {
        'races': n,
        'profit_jpy': total,
        'max_drawdown_jpy': drawdown,
        'sharpe_annualised': mean / sd * math.sqrt(RACES_PER_YEAR) if sd else None,
    }


def settle(forecasts, *, promote=True):
    """Both betting rules for one run; ``promote`` affects flat WIN only."""
    flat, kelly = flat_win(forecasts, promote=promote), capped_kelly(forecasts)
    return {
        'races': len(forecasts),
        'flat_win': {**risk(flat), 'roi_pct': sum(flat) / len(flat)},  # JPY 100 per race, so profit per race is a percentage
        'capped_kelly': {**risk(kelly), 'return_pct': 100 * sum(kelly) / BANKROLL, 'final_bankroll_jpy': BANKROLL + sum(kelly)},
    }


def settle_runs(root, run_ids, source, *, promote=True):
    """Settle each run in its own account, then average the runs race by race."""
    runs = {run_id: load_forecasts(root, run_id, source) for run_id in run_ids}
    result = {'runs': {run_id: settle(f, promote=promote) for run_id, f in runs.items()}}
    if len(runs) > 1:
        if len({tuple(f.race for f in run) for run in runs.values()}) != 1:
            raise Rejected('Runs must cover the same races to be averaged')
        for name, rule in (('flat_win', lambda run: flat_win(run, promote=promote)), ('capped_kelly', capped_kelly)):
            series = [rule(run) for run in runs.values()]
            result.setdefault('mean_of_runs', {})[name] = risk([sum(x) / len(series) for x in zip(*series, strict=True)])
    return result
