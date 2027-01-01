"""Recompute Tables 2, 3, 8, 13 and 14 of the paper from the per-run files and render results/README.md.

python scripts/check_results.py            # check the numbers, then rewrite results/README.md
python scripts/check_results.py --check    # check only; exit 1 on any difference
"""

import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from jockeybench.analysis.settlement import BANKROLL, TICKET  # noqa: E402
from jockeybench.analysis.statistics import holm, paired_contrast  # noqa: E402

RESULTS = ROOT / 'results'
SOURCE, TARGET = RESULTS / 'paper-v2.json', RESULTS / 'README.md'


def read(name):
    with open(RESULTS / name, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def recompute():
    """Every Table 2 value of every configuration from ``runs.csv`` and ``runs-daily.csv``."""
    daily, runs = defaultdict(dict), defaultdict(lambda: defaultdict(dict))
    for row in read('runs-daily.csv'):
        daily[row['run_id']][row['day']] = (int(row['races']), float(row['log_gain']))
    for row in read('runs.csv'):
        runs[row['model']][row['round']][row['arm']] = row
    table = {}
    for model, rounds in runs.items():
        reflect = [arms['Reflect'] for arms in rounds.values()]
        races = sum(n for n, _ in daily[reflect[0]['run_id']].values())
        mean = lambda key: statistics.mean(float(r[key]) for r in reflect)  # noqa: B023
        contrast = paired_contrast([(daily[a['Reflect']['run_id']], daily[a['Frozen']['run_id']]) for a in rounds.values()])
        table[model] = {
            'runs': len(reflect),
            'net_per_race': mean('net_per_race'),
            'log_gain_mean': mean('log_gain'),
            'log_gain_sd': statistics.stdev(float(r['log_gain']) for r in reflect),
            'top1_pct': 100 * mean('top1_hits') / races,
            'top3_pct': 100 * mean('top3_hits') / (3 * races),
            'reflect_minus_frozen': contrast['mean'],
            'reflect_minus_frozen_se': contrast['se'],
            'p': contrast['p'],
            'predictors_used': mean('predictors_used'),
            'kelly_pct': 100 * mean('kelly_profit_jpy') / BANKROLL,
            'flat_win_pct': 100 * mean('flat_win_profit_jpy') / (TICKET * races),
        }
    for row, p in zip(table.values(), holm([row['p'] for row in table.values()]), strict=True):
        row.update(holm_p=p, holm_significant=p < 0.05)
    return table


def recompute_workflows(races):
    """Tables 8, 13 and 14 for every model and workflow, and the two summary rows and model-level wins of Table 3."""
    runs = defaultdict(lambda: defaultdict(list))
    for row in read('workflow-runs.csv'):
        runs[row['model']][row['workflow'].lower().replace('-', '_')].append(row)
    values = {
        'log_gain': lambda r: float(r['log_gain']),
        'top1_pct': lambda r: 100 * int(r['top1_hits']) / races,
        'top3_pct': lambda r: 100 * int(r['top3_hits']) / (3 * races),
        'fee_per_race': lambda r: float(r['research_fee']) / races,
        'net_per_race': lambda r: (float(r['gross_reward']) - float(r['research_fee'])) / races,
        'kelly_pnl_jpy': lambda r: int(r['kelly_profit_jpy']),
    }
    means, per_model = {}, {}
    for model, workflows in runs.items():
        for workflow, rows in workflows.items():
            series = {key: [value(r) for r in rows] for key, value in values.items()}
            means[model, workflow] = {key: statistics.mean(x) for key, x in series.items()}
            sd = {key: statistics.stdev(x) for key, x in series.items()}
            by_round = sorted(rows, key=lambda r: int(r['round']))
            gross, fee = (statistics.mean(float(r[key]) for r in rows) for key in ('gross_reward', 'research_fee'))
            per_model.setdefault(model, {})[workflow] = {
                **{'log_gain_mean': means[model, workflow]['log_gain'], 'log_gain_sd': sd['log_gain']},
                **{'top1_pct': means[model, workflow]['top1_pct'], 'top1_sd': sd['top1_pct']},
                **{'top3_pct': means[model, workflow]['top3_pct'], 'top3_sd': sd['top3_pct']},
                **{key: [int(r[key]) for r in by_round] for key in ('flat_win_refund_profit_jpy', 'kelly_profit_jpy')},
                **{'gross_reward': gross, 'research_fee': fee, 'net': gross - fee},
            }
    columns = [key for key in values if key != 'top3_pct']  # Table 3 has no Top-3 column
    summary = {w: {key: statistics.mean(means[m, w][key] for m in runs) for key in columns} for w in ('code_as_policy', 'llm_as_policy')}
    better = lambda model, key: (means[model, 'code_as_policy'][key] > means[model, 'llm_as_policy'][key]) != (key == 'fee_per_race')
    wins = {key: f'{sum(better(m, key) for m in runs)}/{len(runs)}' for key in columns}
    return per_model, summary, wins


def workflow_differences(doc):
    """Printed cells of Tables 3, 8, 13 and 14 that ``workflow-runs.csv`` does not reproduce, and any clash with ``runs.csv``."""
    block, problems = doc['workflow_comparison'], []
    per_model, summary, wins = recompute_workflows(doc['window']['races'])
    digits = {'log_gain': 3, 'log_gain_mean': 3, 'log_gain_sd': 3, 'fee_per_race': 1, 'net_per_race': 1, 'kelly_pnl_jpy': 0}

    def compare(name, computed, printed, percent_digits):
        for key, value in computed.items():
            exact = isinstance(value, list)  # the yen profits of rounds 1 to 3
            if value != printed[key] if exact else abs(value - printed[key]) > 0.5000001 * 10 ** -digits.get(key, percent_digits):
                problems.append(f'{name}: {key}')

    for row in block['per_model']:
        for workflow in ('code_as_policy', 'llm_as_policy'):
            compare(f'{row["model"]}, {workflow}', per_model[row['model']][workflow], row[workflow], 2)
    for row in block['summary']:
        compare(f'Table 3, {row["workflow"]}', summary[row['workflow'].lower().replace('-', '_')], row, 1)
    if wins != block['code_as_policy_better_on']:
        problems.append('Table 3: model-level wins')
    main = {row['run_id']: row for row in read('runs.csv')}
    for row in read('workflow-runs.csv'):
        shared = ('model', 'round', 'log_gain', 'top1_hits', 'top3_hits', 'kelly_profit_jpy')
        if row['workflow'] == 'code-as-policy' and any(row[key] != main[row['run_id']][key] for key in shared):
            problems.append(f'{row["run_id"]} differs between runs.csv and workflow-runs.csv')
    return problems


def differences(doc):
    """Table 2 cells that the per-run files do not reproduce."""
    pairs = defaultdict(set)
    for row in read('runs.csv'):
        pairs[row['model'], row['round']].add(row['arm'])
    broken = [f'{model}: round {number} is not a Reflect and Frozen pair' for (model, number), arms in pairs.items() if len(arms) != 2]
    if broken:
        return broken
    computed = recompute()
    printed = {row['model']: row for row in doc['main']['rows']}
    if computed.keys() != printed.keys():
        return ['the configurations differ']
    keys = [k for k in next(iter(printed.values())) if k != 'model']
    return [f'{m}: {k}' for m, row in printed.items() for k in keys if abs(computed[m][k] - row[k]) > 1e-4]


def signed(value, digits):
    if value is None:
        return '–'
    text = f'{value:+.{digits}f}'
    return text[1:] if float(text) == 0 else text.replace('-', '−')


def plain(value, digits):
    return '–' if value is None else f'{value:.{digits}f}'.replace('-', '−')


def table(header, align, rows):
    lines = ['| ' + ' | '.join(header) + ' |', '| ' + ' | '.join(align) + ' |']
    lines += ['| ' + ' | '.join(row) + ' |' for row in rows]
    return '\n'.join(lines)


def main_table(doc):
    header = [
        'Model',
        'Net / race',
        'Log gain ± SD',
        'Top-1 %',
        'Top-3 %',
        'Reflect − Frozen ± SE',
        'Predictors used',
        'Kelly %',
        'Flat WIN %',
    ]
    rows = [
        [
            row['model'],
            signed(row['net_per_race'], 1),
            f'{plain(row["log_gain_mean"], 3)} ± {plain(row["log_gain_sd"], 3)}',
            plain(row['top1_pct'], 1),
            plain(row['top3_pct'], 1),
            f'{signed(row["reflect_minus_frozen"], 3)} ± {plain(row["reflect_minus_frozen_se"], 3)}'
            + ('\\*' if row['holm_significant'] else ''),
            plain(row['predictors_used'], 1),
            signed(row['kelly_pct'], 1),
            signed(row['flat_win_pct'], 1),
        ]
        for row in doc['main']['rows']
    ]
    return table(header, ['---'] + ['---:'] * 8, rows)


def reference_table(doc):
    header = ['Reference', 'Net / race', 'Log gain', 'Top-1 %', 'Top-3 %', 'Kelly %', 'Flat WIN %']
    rows = [
        [
            row['reference'],
            signed(row['net_per_race'], 1),
            plain(row['log_gain'], 3),
            plain(row['top1_pct'], 1),
            plain(row['top3_pct'], 1),
            signed(row['kelly_pct'], 1),
            signed(row['flat_win_pct'], 1),
        ]
        for row in doc['references']['rows']
    ]
    return table(header, ['---'] + ['---:'] * 6, rows)


def workflow_tables(doc):
    block = doc['workflow_comparison']
    header = ['Workflow', 'Log gain', 'Top-1 %', 'Fee / race', 'Net / race', 'Kelly P&L (JPY)']
    rows = [
        [
            row['workflow'],
            plain(row['log_gain'], 3),
            plain(row['top1_pct'], 1),
            plain(row['fee_per_race'], 1),
            plain(row['net_per_race'], 1),
            f'{row["kelly_pnl_jpy"]:,}'.replace('-', '−'),
        ]
        for row in block['summary']
    ]
    wins = block['code_as_policy_better_on']
    keys = ['log_gain', 'top1_pct', 'fee_per_race', 'net_per_race', 'kelly_pnl_jpy']
    rows.append(['Code-as-policy better on', *[wins[key] for key in keys]])
    summary = table(header, ['---'] + ['---:'] * 5, rows)

    header = ['Model', 'Log gain: code', 'Log gain: LLM', 'Top-1 %: code', 'Top-1 %: LLM', 'Top-3 %: code', 'Top-3 %: LLM']
    rows = []
    for row in block['per_model']:
        code, llm = row['code_as_policy'], row['llm_as_policy']
        cells = [row['model']]
        for mean, sd, digits in (('log_gain_mean', 'log_gain_sd', 3), ('top1_pct', 'top1_sd', 2), ('top3_pct', 'top3_sd', 2)):
            cells += [f'{plain(arm[mean], digits)} ± {plain(arm[sd], digits)}' for arm in (code, llm)]
        rows.append(cells)
    return summary, table(header, ['---'] + ['---:'] * 6, rows)


def render(doc):
    paper, main, window = doc['paper'], doc['main'], doc['window']
    summary, per_model = workflow_tables(doc)
    llm_runs = [row for row in read('workflow-runs.csv') if row['workflow'] == 'LLM-as-policy']
    resumed = sum(row['resumed'] == 'yes' for row in llm_runs)
    rebuilt = sum(row['report_rebuilt'] == 'yes' for row in llm_runs)
    days = window['race_days']
    return f"""# Results

Results based on [arXiv:{paper['arxiv']}{paper['version']}](https://arxiv.org/abs/{paper['arxiv']}{paper['version']}), with the workflow update described below. All runs use the
same {window['races']} JRA races over {len(days)} race days ({days[0]} to {days[-1]}).

| File | Contents |
| --- | --- |
| [`runs.csv`](runs.csv) | One row per code-as-policy run: {main['configurations']} configurations × {main['runs_per_arm']} rounds × Reflect and Frozen |
| [`runs-daily.csv`](runs-daily.csv) | Mean log gain of each of those runs on each race day |
| [`workflow-runs.csv`](workflow-runs.csv) | The 54 runs used to update Tables 3, 8, 13 and 14 |
| [`superseded-runs.csv`](superseded-runs.csv) | Original GLM-5.3 LLM-as-policy rounds 1 and 2 from arXiv v2 and the reason for replacement |
| [`paper-v2.json`](paper-v2.json) | Table values including the updated workflow comparison |

`python scripts/check_results.py` recomputes Tables 2, 3, 8, 13 (run profits) and 14 from these files, with every standard error and Holm-adjusted
p-value, and regenerates this page. `round` is the repeat number of the paper: rounds 1 to 3 of nine models form the workflow
comparison, and Appendix D cites repeats by it.

## Table 2: code-as-policy, {main['configurations']} configurations

Each row averages {main['runs_per_arm']} Reflect runs, each paired with a Frozen control. Rows are ranked by net score per race.

{main_table(doc)}

\\* significant after Holm correction over the {main['holm_family']} configurations.

{reference_table(doc)}

## Tables 3 and 8: code-as-policy vs. LLM-as-policy

{doc['workflow_comparison']['models']} models, {doc['workflow_comparison']['runs_per_model_per_workflow']} runs per model per workflow. Of the {len(llm_runs)} LLM-as-policy runs, {resumed} resumed from a checkpoint
and {rebuilt} had their reports rebuilt after the last race. Neither procedure changed any sealed forecast.

After arXiv v2, we replaced GLM-5.3 LLM-as-policy rounds 1 and 2 with complete reruns because API rate limits
(HTTP 429) triggered the cost guard. This affected 27 of 29 fallback forecasts in round 1 and all 39 in round 2.
Of the 27 in round 1, 23 were tagged `cost_safety_stop` and 4 were tagged `runtime_failure` with the same cost stop
recorded at finalization. The two remaining fallbacks followed invalid terminal actions.

The updated GLM-5.3 and overall LLM-as-policy results therefore differ from v2. We kept round 3 and all code-as-policy
runs unchanged. The round 2 rerun includes seven scored day-1 fallbacks caused by model-generated requests exceeding
the context limit. See [`superseded-runs.csv`](superseded-runs.csv) for the original two runs.

{summary}

{per_model}

## Columns

* **Net / race:** forecast reward minus research fees, in score-yen per race (paper §3.4). Tables 3 and 8 use the
  common workflow rescoring of Appendix A.5.2.
* **Log gain:** mean of ln[n · (0.98 p + 0.02 / n)] for the winner, with p the sealed win probability and n the
  field size. A uniform forecast scores 0.
* **± SD:** sample standard deviation across runs of the same configuration.
* **Top-1 / Top-3:** share of races whose top pick won / share of the predicted top three that finished in the top three.
* **Reflect − Frozen:** paired log-gain difference between daily revision and the frozen initial predictor, with a
  day-clustered standard error.
* **Predictors used:** mean number of distinct predictors a Reflect run deployed.
* **Kelly %:** return on a JPY 100,000 bankroll under WIN staking capped at 1% of the day-start bankroll.
* **Flat WIN %:** return of JPY 100 on the top pick of every race. Both are settled at official dividends, takeout included.

Two columns of the run files need care:

* **Flat WIN profit** treats a scratched top pick in two ways. `flat_win_profit_jpy` in `runs.csv` backs the next starter
  (Table 2, Appendix A.5.3). `flat_win_refund_profit_jpy` in `workflow-runs.csv` refunds the ticket (Table 13, Appendix A.5.5).
  For the runs in both files they differ by at most JPY 160.
* **Reward** in `workflow-runs.csv` pays the Top-1 term for every forecast (Appendix A.5.2), so `gross_reward` minus
  `research_fee` can differ from `net_per_race` in `runs.csv`, which pays it only for a validated predictor (§3.4).

All values are aggregates. No race, runner or JRDB record is included.
"""


def main(argv=None):
    check = (sys.argv[1:] if argv is None else argv) == ['--check']
    doc = json.loads(SOURCE.read_text(encoding='utf-8'))
    problems = [f'not reproduced from the runs: {cell}' for cell in differences(doc) + workflow_differences(doc)]
    text = render(doc)
    if not check and not problems:
        TARGET.write_text(text, encoding='utf-8')
    elif not TARGET.exists() or TARGET.read_text(encoding='utf-8') != text:
        problems.append('results/README.md is out of date')
    print(
        '\n'.join(problems)
        or f'PASS: Tables 2, 3, 8, 13 and 14 reproduced from {len(read("runs.csv"))} main runs and {len(read("workflow-runs.csv"))} workflow runs'
    )
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
