"""Run the whole code-as-policy pipeline on fabricated races in under a minute: no JRDB data, no API key, no model call."""

import argparse
import json
import time
from dataclasses import replace
from pathlib import Path

from .config import Config
from .errors import Rejected
from .synthetic import RACES_PER_DAY, SYNTHETIC_VERSION, WINDOW_DAYS, is_synthetic, write_database

RUN_ID = 'simple-logit'


def prepare(folder):
    """Write the synthetic database and one configuration per workflow; keep existing ones."""
    folder = Path(folder).absolute()
    database = folder / 'synthetic.sqlite'
    if not database.exists():
        write_database(database)
    elif not is_synthetic(database):
        raise Rejected(f'{database} was not written by this command')
    common = {'source': str(database), 'managed_root': str(folder / 'runs'), 'smoke_days': len(WINDOW_DAYS)}
    configs = {'code-as-policy': common, 'llm-as-policy': {**common, 'tariff': {'hit_bonus_yen': 0}}}
    for name, value in configs.items():
        (folder / f'{name}.json').write_text(json.dumps(value, indent=2) + '\n')
    return folder


def run_demo(folder):
    from .agents.reference import ProgramReference
    from .analysis.settlement import settle_runs
    from .audit.reexecution import reexecute
    from .audit.replay import replay
    from .runner import Run

    folder = prepare(folder)
    config = Config.load(folder / 'code-as-policy.json')
    run = Run(replace(config, arm='A'), RUN_ID, ProgramReference('R2'))
    try:
        report = run.run()
        audits = replay(run.config, run.state, run.source), reexecute(run.config, run.state, run.source)
        betting = settle_runs(config.managed_root, [RUN_ID], run.source)['runs'][RUN_ID]
    finally:
        run.close()
    return report, audits, betting


def main(argv=None):
    parser = argparse.ArgumentParser(prog='jockeybench demo', description=__doc__)
    parser.add_argument('--dir', default='demo', help='folder for the database, configurations and runs (default: demo)')
    args = parser.parse_args(argv)
    from .cli import refuse_native_windows

    if refuse_native_windows():
        return 2
    started = time.monotonic()
    try:
        report, (replayed, reexecuted), betting = run_demo(args.dir)
    except (Rejected, OSError, ValueError) as exc:
        print(json.dumps({'status': 'stopped', 'reason': str(exc)}))
        return 2
    scores = report['scores']
    print(f'''Fabricated archive ({SYNTHETIC_VERSION}): {report['scored_races']} races on {len(WINDOW_DAYS)} days, {RACES_PER_DAY} per day.
Agent: the simple logit reference (R2). It bought evidence, fitted a program in the sandbox and sealed a forecast per race.

  log gain over uniform   {report['mean_smoothed_log_gain']:+.3f} nats per race
  top-1 / top-3           {scores['top1_accuracy']:.1%} / {scores['top3_precision']:.1%}
  net score               {report['net_A_per_scored_race']:+.1f} score-yen per race (reward {report['revenue_yen']:.0f}, fees {report['cost_yen']:.0f} in total)
  capped-Kelly WIN bets   {betting['capped_kelly']['return_pct']:+.1f}% of the bankroll
  audits                  {replayed['verified_score_revenues']} scores replayed, {reexecuted['matches']}/{report['scored_races']} programs re-executed identically

Fabricated races say nothing about real ones. Done in {time.monotonic() - started:.0f} s; files are in {args.dir}/.

Try your own model on the same races (this calls your endpoint; see docs/RUNNING.md for the provider file):
  jockeybench code-as-policy --config {args.dir}/code-as-policy.json run --run-id my-model --provider-config provider.local.json
  jockeybench llm-as-policy --config {args.dir}/llm-as-policy.json run --run-id my-model-llm --provider-config provider.local.json''')
    return 0
