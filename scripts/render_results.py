"""Render results/README.md from results/paper-v2.json.

python3 scripts/render_results.py            # rewrite results/README.md
python3 scripts/render_results.py --check    # exit 1 if the file is out of date
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'results' / 'paper-v2.json'
TARGET = ROOT / 'results' / 'README.md'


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
    days = window['race_days']
    return f"""# Results

Aggregates behind the tables of [arXiv:{paper['arxiv']}{paper['version']}](https://arxiv.org/abs/{paper['arxiv']}{paper['version']}).
This file is generated from [`paper-v2.json`](paper-v2.json) by `python3 scripts/render_results.py`.

All runs use the same {window['races']} JRA races over {len(days)} race days ({days[0]} to {days[-1]}).

## Table 2: code-as-policy, {main['configurations']} configurations

Each row averages {main['runs_per_arm']} Reflect runs, each paired with a Frozen control. Rows are ranked by net score per race.

{main_table(doc)}

\\* significant after Holm correction over the {main['holm_family']} configurations.

{reference_table(doc)}

## Tables 3 and 8: code-as-policy vs. LLM-as-policy

{doc['workflow_comparison']['models']} models, {doc['workflow_comparison']['runs_per_model_per_workflow']} runs per model per workflow. The runs are listed in
[`artifacts/workflow-cohort.csv`](../artifacts/workflow-cohort.csv).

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

All values are aggregates. No race, runner or JRDB record is included.
"""


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    text = render(json.loads(SOURCE.read_text(encoding='utf-8')))
    if argv == ['--check']:
        current = TARGET.read_text(encoding='utf-8') if TARGET.exists() else ''
        print('PASS' if current == text else 'FAIL: results/README.md is out of date')
        return 0 if current == text else 1
    TARGET.write_text(text, encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
