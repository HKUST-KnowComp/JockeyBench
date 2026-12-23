"""Fixtures of the LLM-as-policy unit tests, on the fabricated archive of ``tests/conftest.py``."""

import copy
from dataclasses import replace
from types import FunctionType, SimpleNamespace

import pytest

from jockeybench.clock import cutoff, release
from jockeybench.research.adaptive import domains as adaptive_domains
from jockeybench.research.finegrained_v3 import domains
from jockeybench.research.policy_amortized.compact_evidence.schema import schema_fields
from jockeybench.research.runner import basic_card


@pytest.fixture
def run(service):
    service.config = replace(service.config, limits=replace(service.config.limits, page_size=8, strategy_calls=64))
    service.state.update(binding={'source': service.source.manifest()}, scores={}, release_ledger={})
    return SimpleNamespace(state=service.state, service=service, source=service.source, config=service.config, persist=lambda: None)


@pytest.fixture
def prepared(run):
    """The first race with exactly five earlier starts per horse and its basic card already bought."""
    con = run.source.con
    for i, day in enumerate(('2023-11-27', '2023-11-28', '2023-11-29')):
        rid, reviewed = f'marginal-support-{i}', release(day) + 5 * 86400
        con.execute(
            'INSERT INTO races SELECT ?,?,?,?,?,context FROM races WHERE id=?',
            (rid, day, cutoff(day), release(day) - 3600, reviewed, 'raw0'),
        )
        con.execute(
            'INSERT INTO entries SELECT ?,number,horse_id,jockey_id,trainer_id,pre,history,settlement,? FROM entries WHERE race_id=?',
            (rid, reviewed, 'raw0'),
        )
        con.execute('INSERT INTO expanded_race_ids VALUES(?,?)', (rid, run.source.token('race', rid)))
    con.commit()
    run.config = replace(run.config, tariff=replace(run.config.tariff, multiplier=0.5))
    run.service.config = run.config
    run.source.projection_version = run.config.projection
    run._test_precard = copy.deepcopy(run.state)
    raw = run.service.call('card', {'race_id': run.state['schedule'][0]['races'][0]})
    run.state['active_initial'] = {'card': basic_card(raw), 'receipt': raw['_cost']}
    return run


def uncached_fetch(run, action, race):
    """The full native price of one query, without the cache that evidence plans share: the reference for marginal costs."""
    scope = {**adaptive_domains.fetch.__globals__, 'backend': domains.backend}
    return FunctionType(adaptive_domains.fetch.__code__, scope)(run, action, race)


def clone(run):
    """An independent copy of a run that shares its source, as after a restart."""
    other = copy.copy(run)
    other.state = copy.deepcopy(run.state)
    other.service = copy.copy(run.service)
    other.__dict__.pop('_verified_source_epoch', None)
    other.service.state = other.state
    other.persist = lambda: None
    return other


@pytest.fixture
def full():
    schema_fields()

    def observation(domain, number, value):
        return {
            'domain': domain,
            'arguments': {'horse_number': number} if number is not None else {},
            'observation': value,
            'provenance': {'evidence_id': 'internal', 'service_operation': 'op'},
            'receipt': {'total_micro': 100, 'charged_cells': 23},
        }

    start = {
        'race_id': 'race_shared',
        'day_index': -10,
        'race_facts': {'surface': 'turf', 'distance': 1600, 'grade': 'G3', 'rainfall': None},
        'runner_facts': {'draw': 2, 'earned_prize': 1.0, 'sex': 'opaque'},
        'values': {'finish': 1, 'abnormal': False, 'last3f_tenths_sec': None},
        'missing': {'last3f_tenths_sec': 'blank', 'margin_tenths_sec': 'absent'},
        'label_scope': 'released historical outcomes',
    }
    result = {
        'schema': 'evidence-package-v1',
        'race_id': 'race_current',
        'entrants': ['02', '01'],
        'observations': [
            observation(
                'track_context',
                None,
                {'facts': {'surface': 'dirt', 'distance': 1200}, 'missing': {'rainfall': 'absent'}, 'feature_asof': 'previous_day_21_jst'},
            )
        ],
    }
    for h in result['entrants']:
        result['observations'].append(
            observation(
                'recent_history',
                h,
                {
                    'horse_number': h,
                    'starts': [copy.deepcopy(start), {**copy.deepcopy(start), 'race_id': 'race_older', 'day_index': -20}],
                    'scope': 'latest five',
                },
            )
        )
        result['observations'].append(
            observation(
                'training',
                h,
                {
                    'horse_number': h,
                    'training': {'effort': 'opaque', 'furlongs': 5, 'early_time': None, 'late_time': 1.25},
                    'missing': {'early_time': 'blank'},
                    'feature_asof': 'previous_day_21_jst',
                    'billing_scope': 'whole-race',
                },
            )
        )
        result['observations'].append(
            observation(
                'condition_stats',
                h,
                {
                    'horse_number': h,
                    'sample_starts': 2,
                    'labelled_starts': 1,
                    'groups': [
                        {'surface': 'turf', 'distance': 1600, 'starts': 1, 'wins': 1, 'top3': 1},
                        {'surface': 'dirt', 'distance': None, 'starts': 0, 'wins': 0, 'top3': 0},
                    ],
                    'scope': 'not lifetime',
                },
            )
        )
    return result
