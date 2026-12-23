"""Offline analysis on your own archive: the large-sample baselines and betting settlement. No model is called."""

import argparse
import json
import sys

from ..config import Config
from ..errors import Rejected


def build_parser():
    parser = argparse.ArgumentParser(prog='jockeybench analyze', description=__doc__)
    parser.add_argument('--config', help='JSON configuration (defaults: the paper protocol)')
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('baselines', help='fit and score F18, FAGENT and FV5 and the price references (Table 6)')
    p.add_argument('--features', nargs='+', choices=('F18', 'FAGENT', 'FV5'), default=['F18'], help='F18 is the baseline of Table 2')
    p.add_argument('--train-start', default='2018-01-01', help='first training race day')
    p.add_argument('--workers', type=int, help='feature extraction processes (default: all cores but one)')
    p = sub.add_parser('settle', help='settle completed runs with flat and capped-Kelly WIN bets at official dividends')
    p.add_argument('--run-id', nargs='+', required=True, help='runs of either workflow under the configured root')
    p.add_argument(
        '--refund-scratched',
        action='store_true',
        help='refund a scratched flat WIN pick, as in Table 13, instead of backing the next starter, as in Table 2',
    )
    return parser


def execute(args, config):
    from ..data.source import Source

    if args.command == 'baselines':
        from .baselines import run

        progress = lambda text: print(text, file=sys.stderr, flush=True)
        return run(config, args.features, train_start=args.train_start, workers=args.workers, progress=progress)
    from .settlement import settle_runs

    source = Source(config.source, config.limits.cache_mib)
    try:
        return settle_runs(config.managed_root, args.run_id, source, promote=not args.refund_scratched)
    finally:
        source.close()


def main(argv=None):
    from ..cli import refuse_native_windows, require_experiment_host

    args = build_parser().parse_args(argv)
    if refuse_native_windows():
        return 2
    try:
        config = Config.load(args.config)
        require_experiment_host(config.source)
        result = execute(args, config)
    except (Rejected, OSError, ValueError) as exc:
        print(json.dumps({'status': 'stopped', 'reason': str(exc)}))
        return 2
    print(json.dumps(result, indent=2))
    return 0
