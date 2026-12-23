"""Run LLM-as-policy: an evidence plan written by the agent, and a fresh LLM forecast of every race."""

import argparse
import json
from dataclasses import replace

from jockeybench.config import Config
from jockeybench.errors import Pending, Rejected

from .profile import ARMS, provider_settings, validate_config


def build_parser(prog='jockeybench llm-as-policy'):
    from jockeybench.cli import WINDOWS_GUIDANCE

    parser = argparse.ArgumentParser(prog=prog, description=__doc__, epilog=WINDOWS_GUIDANCE)
    parser.add_argument('--config', help='JSON configuration with hit_bonus_yen 0 (defaults: the paper protocol)')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('doctor', help='check the source and the schedule')
    run = sub.add_parser('run', help='start a new Reflect (adaptive) or Frozen run; stopped runs are not resumed')
    run.add_argument('--run-id', required=True)
    run.add_argument('--provider-config', required=True, help='provider settings with prices and a cost limit; no key')
    run.add_argument('--arm', choices=tuple(ARMS), default='adaptive')
    run.add_argument('--initial-from', help='completed adaptive run in the same root; required for frozen')
    for name in ('report', 'replay-audit'):
        sub.add_parser(name).add_argument('--run-id', required=True)
    return parser


def main(argv=None, *, prog='jockeybench llm-as-policy'):
    args = build_parser(prog).parse_args(argv)
    from jockeybench.cli import refuse_native_windows

    if refuse_native_windows():
        return 2
    try:
        config = Config.load(args.config)
        if args.config is None:
            config = replace(config, tariff=replace(config.tariff, hit_bonus_yen=0))
        validate_config(config)
        from .public import audit, execute, read_report, run_path

        if getattr(args, 'run_id', None):
            run_path(config, args.run_id)
        if args.command == 'report':
            result = read_report(config, args.run_id)
        else:
            from jockeybench.cli import require_experiment_host

            require_experiment_host(config.source)
            if args.command == 'doctor':
                from jockeybench.cli import execute as program_execute

                result = program_execute(args, config)
                result.update(setting='llm-as-policy', profile='jockeybench-research-v1')
            elif args.command == 'replay-audit':
                result = audit(config, args.run_id)
            else:
                from pathlib import Path

                from jockeybench.agents.provider import require_credential

                settings = provider_settings(json.loads(Path(args.provider_config).read_text()))
                require_credential(settings)
                result = execute(config, args.run_id, settings, arm=args.arm, initial_from=args.initial_from)
    except (Pending, Rejected, OSError, ValueError) as exc:
        print(json.dumps({'status': 'stopped', 'reason': str(exc), 'restart_allowed': False}))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
