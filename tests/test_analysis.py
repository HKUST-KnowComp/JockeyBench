"""Offline analysis: settlement rules, paired inference, baselines and the published result files."""

import importlib.util
import math
import re
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from jockeybench.analysis import baselines
from jockeybench.analysis.settlement import Forecast, capped_kelly, flat_win, kelly_fraction, risk, settle
from jockeybench.analysis.statistics import clustered_mean, holm, paired_contrast
from jockeybench.config import Config

ROOT = Path(__file__).parents[1]


def forecast(day='d1', p=0.5, quote=4.0, dividend=300, winner='1', scratched=()):
    """Two runners; ``1`` is the top pick."""
    return Forecast(
        race=f'{day}-{p}-{quote}-{winner}',
        day=day,
        ranking=('1', '2'),
        probabilities={'1': p, '2': 1 - p},
        quotes={'1': quote, '2': 2.0},
        dividends={winner: dividend},
        scratched=frozenset(scratched),
    )


def test_flat_win_settles_the_first_starter_or_refunds_the_original_pick():
    won, lost, gone = forecast(), forecast(winner='2'), forecast(winner='2', scratched=['1'])
    assert flat_win([won, lost, gone]) == [200, -100, 200]  # the scratched pick is replaced by the winner
    assert flat_win([won, lost, gone], promote=False) == [200, -100, 0]
    assert settle([gone])['flat_win']['profit_jpy'] == 200 and settle([gone], promote=False)['flat_win']['profit_jpy'] == 0


def test_kelly_fraction_is_capped_and_needs_an_edge_at_the_quote():
    assert float(kelly_fraction(0.5, 4.0)) == 0.01
    assert float(kelly_fraction(0.252, 4.0)) == pytest.approx(0.008 / 3)
    assert kelly_fraction(0.25, 4.0) == 0  # p * odds is exactly 1
    assert kelly_fraction(0.9, None) == 0


def test_capped_kelly_stakes_whole_tickets_of_the_day_start_bankroll():
    races = [
        forecast(winner='1'),
        forecast(winner='2'),
        forecast('d2', winner='2'),
        forecast('d2', quote=None),
        forecast('d2', scratched=['1'], winner='2'),
    ]
    # Day one stakes 1,000 twice (+2,000, -1,000); day two starts from 101,000 and floors 1,010 to 1,000.
    assert capped_kelly(races) == [2000.0, -1000.0, -1000.0, 0.0, 0.0]


def test_risk_reports_drawdown_from_the_running_peak():
    value = risk([100, -300, 50, -100])
    assert value['profit_jpy'] == -250 and value['max_drawdown_jpy'] == 350
    assert value['sharpe_annualised'] < 0 and risk([0, 0])['sharpe_annualised'] is None
    assert settle([forecast()])['flat_win']['roi_pct'] == 200


def test_clustered_mean_matches_the_formula_and_treats_a_null_contrast_as_p_one():
    days = [(2, 1.0), (3, 0.0), (5, 0.4)]
    mean = (2 * 1.0 + 5 * 0.4) / 10
    se = math.sqrt(3 / 2 * sum((n * (v - mean)) ** 2 for n, v in days)) / 10
    value = clustered_mean(days)
    assert value['mean'] == pytest.approx(mean) and value['se'] == pytest.approx(se) and 0 < value['p'] < 1
    assert clustered_mean([(2, 0.0), (3, 0.0)])['p'] == 1.0


def test_repeats_are_averaged_within_a_day_and_never_add_clusters():
    a, b = {'d1': (2, 0.3), 'd2': (4, 0.1)}, {'d1': (2, 0.1), 'd2': (4, 0.2)}
    assert paired_contrast([(a, b)]) == paired_contrast([(a, b), (a, b)])
    with pytest.raises(ValueError, match='same days'):
        paired_contrast([(a, {'d1': (2, 0.0)})])


def test_holm_steps_down_and_stays_monotone():
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])


def test_logit_gradient_and_dead_heat_targets():
    rng = np.random.default_rng(0)
    x, y, sizes = rng.normal(size=(7, 3)), np.array([1, 0, 0, 0.5, 0.5, 0, 0]), np.array([3, 4])
    w = rng.normal(size=3)
    _, gradient = baselines._logit_loss(w, x, y, sizes, 2.0)
    step = 1e-6 * np.eye(3)
    numeric = [(baselines._logit_loss(w + d, x, y, sizes, 2.0)[0] - baselines._logit_loss(w - d, x, y, sizes, 2.0)[0]) / 2e-6 for d in step]
    assert gradient == pytest.approx(numeric, abs=1e-6)


def test_baselines_learn_from_pre_window_races_only(tmp_path):
    from jockeybench.synthetic import write_database

    write_database(tmp_path / 'synthetic.sqlite')
    config = replace(Config(), source=str(tmp_path / 'synthetic.sqlite'), smoke_days=3)
    train, window = baselines.load_races(config, '2023-10-07', workers=2)
    assert (len(train), len(window)) == (192, 24) and max(r.day for r in train) < config.start <= min(r.day for r in window)
    fitting, selection, calibration = baselines.split(train)
    assert fitting[-1].day < selection[0].day and selection[-1].day < calibration[0].day
    assert window[0].features['F18'].shape[1] == 18
    logits, info = baselines.fit_family('F18', train, window)
    gain = baselines.summarise(window, [r.score(z) for r, z in zip(window, logits, strict=True)])['log_gain']
    closing = baselines.summarise(window, [r.score_probabilities(baselines.implied(r, 'closing')) for r in window])['log_gain']
    assert 0 < gain < closing and info['l2'] in baselines.L2_GRID


@pytest.fixture
def check_results():
    spec = importlib.util.spec_from_file_location('check_results', ROOT / 'scripts' / 'check_results.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_published_tables_are_reproduced_from_the_per_run_files(check_results):
    assert check_results.main(['--check']) == 0


@pytest.mark.parametrize('name,column', [('runs.csv', 'net_per_race'), ('workflow-runs.csv', 'research_fee'), ('runs.csv', 'round')])
def test_a_changed_run_file_is_noticed(check_results, monkeypatch, name, column):
    read = check_results.read

    def changed(requested):
        rows = read(requested)
        if requested == name:
            row = next(r for r in rows if r['model'] == 'DeepSeek-V4.1-Flash')
            row[column] = '7' if column == 'round' else str(float(row[column]) + 400)
        return rows

    monkeypatch.setattr(check_results, 'read', changed)
    assert check_results.main(['--check']) == 1


def test_round_is_the_repeat_number_of_the_run(check_results):
    """The paper compares workflows on rounds 1 to 3 and cites repeats by number."""
    rounds = {}
    for row in check_results.read('runs.csv'):
        named = re.search(r'-rep(\d)|-r(\d)-', row['run_id'])
        assert int(row['round']) == (int(named[1] or named[2]) if named else 1), row['run_id']
        rounds.setdefault((row['model'], row['arm']), []).append(row['round'])
    assert all(sorted(values) == list('12345') for values in rounds.values())
