"""A fabricated archive with the database layout of a real one, so every workflow runs without JRDB data.

Horses, jockeys and trainers have hidden abilities that drive finishes, odds and the visible facts, so a program that
reads past form beats a uniform forecast and the closing price beats both. Names, codes and results are invented; scores
on this archive test an installation or an agent's plumbing and say nothing about real racing.
"""

import json
import math
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from .clock import cutoff
from .importer.build import SCHEMA, legacy_token, review_release, stamp
from .importer.pseudonymize import VERSION, rekey

SYNTHETIC_VERSION = 'jockeybench-synthetic-v1'
SUPPORT_START, SUPPORT_WEEKS = date(2023, 10, 7), 12  # Saturdays and Sundays before the window
WINDOW_DAYS = ('2024-01-06', '2024-01-07', '2024-01-13')
RACES_PER_DAY, HORSES, JOCKEYS, TRAINERS = 8, 420, 45, 35
TAKEOUT = 0.2


def is_synthetic(path):
    """Whether ``path`` is a database written by :func:`write_database`."""
    if not Path(path).is_file():
        return False
    con = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        row = con.execute("SELECT value FROM metadata WHERE key='import_version'").fetchone()
        return row is not None and row[0] == SYNTHETIC_VERSION
    except sqlite3.DatabaseError:
        return False
    finally:
        con.close()


def _days():
    weekends = [SUPPORT_START + timedelta(days=7 * week + extra) for week in range(SUPPORT_WEEKS) for extra in (0, 1)]
    return [d.isoformat() for d in weekends] + list(WINDOW_DAYS)


def _horse(rng, number):
    return {
        'id': f'{19000000 + number}',
        'ability': rng.gauss(0, 1),
        'closing': rng.uniform(-1, 1),  # front runner (-) or closer (+)
        'sex': rng.choice((1, 1, 2, 3)),
        'birth': date(rng.choice((2018, 2019, 2020, 2021)), rng.randint(2, 5), rng.randint(1, 28)),
        'sire': f'SIRE{rng.randrange(60)}',
        'damsire': f'DAMSIRE{rng.randrange(60)}',
        'prize': 0,
        'starts': 0,
        'last': None,
    }


def _race(rng, horses, jockeys, trainers, day):
    """One simulated race: its context and one record per runner, best finish first."""
    context = {
        'distance': rng.choice((1200, 1400, 1600, 1800, 2000, 2400)),
        'surface': rng.choice((1, 2)),
        'direction': rng.choice((1, 2)),
        'course_layout': 1,
        'age_class': rng.choice((12, 13, 14)),
        'condition': rng.choice(('A3', 5, 10, 16)),
        'weight_rule': rng.choice((1, 2, 3)),
        'grade': 6,
        'venue': 5,
        'meeting_day': rng.randint(1, 8),
        'grass_type': 1,
        'grass_height': '8 - 10',
        'rolling': 0,
        'antifreeze': 0,
        'rainfall': round(rng.expovariate(1), 1),
        'forecast_weather': rng.choice((1, 2)),
        'forecast_turf_going': rng.choice((10, 20)),
        'forecast_dirt_going': rng.choice((10, 20)),
        'turf_inner': 1,
        'turf_middle': 1,
        'turf_outer': 1,
    }
    rested = [h for h in horses if h['last'] is None or (date.fromisoformat(day) - h['last']).days >= 12]
    field = rng.sample(rested, rng.randint(8, 15))
    context['declared_runners'] = len(field)
    riders, runners = rng.sample(jockeys, len(field)), []
    for number, (horse, jockey) in enumerate(zip(field, riders, strict=True), 1):
        trainer, weight = trainers[int(horse['id']) % len(trainers)], rng.choice((540, 550, 560, 570))
        strength = 1.1 * horse['ability'] + 0.5 * jockey['skill'] + 0.3 * trainer['skill'] - 0.01 * (weight - 555)
        runners.append({'number': f'{number:02}', 'horse': horse, 'jockey': jockey, 'trainer': trainer, 'weight': weight, 's': strength})
    total = sum(math.exp(r['s']) for r in runners)
    for r in runners:
        r['p'] = math.exp(r['s']) / total
        r['run'] = r['s'] - math.log(-math.log(rng.random()))  # Gumbel noise: P(first) is exactly p
        r['odds'] = max(1.1, math.floor(10 * (1 - TAKEOUT) / r['p']) / 10)
        r['late_odds'] = max(1.1, round(r['odds'] * math.exp(rng.gauss(0, 0.12)), 1))
        r['expert_odds'] = max(1.1, round(r['odds'] * math.exp(rng.gauss(0, 0.35)), 1))
        r['scratched'] = rng.random() < 0.004
    active = sorted((r for r in runners if not r['scratched']), key=lambda r: -r['run'])
    for finish, r in enumerate(active, 1):
        r['finish'], r['margin'] = finish, round(8 * (active[0]['run'] - r['run']))
    return context, runners


def _pre(rng, day, r):
    horse, today = r['horse'], date.fromisoformat(day)
    weeks = (today - horse['last']).days // 7 if horse['last'] else None
    pace = 0.6 * horse['ability'] + rng.gauss(0, 1)
    return {
        'KYI': {
            'carried_weight_tenths_kg': r['weight'],
            'draw': (int(r['number']) + 1) // 2,
            'sex': horse['sex'],
            'blinkers': 0,
            'layoff_weeks': weeks,
            'transport': rng.choice((0, 1)),
            'earned_prize': horse['prize'],
            'class_prize': horse['prize'] // 2,
            'starts_since_stabling': 1 + horse['starts'] % 5,
            'days_since_stabling': rng.randint(10, 60),
            'class_drop': 0,
            'rest_reason': None,
            'hoof_code': rng.randint(1, 5),
            'late_start_rate': round(rng.uniform(0, 30), 1),
            'reference_win_odds': r['expert_odds'],
        },
        'KKA': {
            'sire_turf_top2': rng.randint(5, 30),
            'sire_dirt_top2': rng.randint(5, 30),
            'sire_average_distance': rng.choice((1400, 1600, 1800)),
            'damsire_turf_top2': rng.randint(5, 30),
            'damsire_dirt_top2': rng.randint(5, 30),
            'damsire_average_distance': rng.choice((1400, 1600, 1800)),
        },
        'CHA': {
            'furlongs': 5,
            'early_time': round(680 - 6 * pace),
            'middle_time': round(385 - 3 * pace),
            'late_time': round(120 - 1.5 * pace),
            'effort': rng.randint(1, 3),
            'urging': rng.randint(1, 3),
            'rider_role': rng.randint(1, 4),
            'partner_result': rng.randint(1, 3),
            'partner_class': rng.randint(1, 5),
            'partner_age': rng.randint(2, 6),
            'partner_effort': rng.randint(1, 3),
        },
        'CYB': {'course_type': rng.randint(1, 3), 'distance_type': rng.randint(1, 3)},
        'JOA': {},
        'age_days': (today - horse['birth']).days,
        'cancelled': False,
        'pedigree': {'父馬名': legacy_token('pedigree', horse['sire']), '母父馬名': legacy_token('pedigree', horse['damsire'])},
    }


def _history(rng, context, r):
    if r['scratched']:
        return {'finish': None, 'abnormal': 1, 'venue': context['venue']}
    horse, finish = r['horse'], r['finish']
    return {
        'finish': finish,
        'abnormal': 0,
        'distance': context['distance'],
        'surface': context['surface'],
        'carried_weight_tenths_kg': r['weight'],
        'early3f_tenths_sec': round(355 + 4 * horse['closing'] + 0.3 * r['margin'] + rng.gauss(0, 3)),
        'last3f_tenths_sec': round(350 - 4 * horse['closing'] + 0.5 * r['margin'] + rng.gauss(0, 3)),
        'margin_tenths_sec': r['margin'],
        'corner4_rank': min(context['declared_runners'], max(1, round(finish + 3 * horse['closing'] + rng.gauss(0, 2)))),
        'body_weight': rng.randint(430, 530),
        'body_weight_change': rng.randint(-8, 8),
        'going': context['forecast_turf_going' if context['surface'] == 1 else 'forecast_dirt_going'],
        'venue': context['venue'],
        'race_pace': rng.choice(('H', 'M', 'S')),
        'horse_pace': rng.choice(('H', 'M', 'S')),
        'running_style': 1 + round(1.5 * (horse['closing'] + 1)),
        'path': rng.randint(1, 5),
        'corner4_path': rng.randint(1, 5),
        'trouble': None,
        'early_trouble': None,
        'middle_trouble': None,
        'late_trouble': None,
        'start_adjustment': rng.choice((None, None, None, 1)),
    }


def write_database(path, seed=0):
    """Write the archive to the fresh path ``path``; the same seed gives the same races."""
    path = Path(path)
    if path.exists():
        raise ValueError(f'{path} exists; choose a fresh path')
    path.parent.mkdir(parents=True, exist_ok=True)
    rng, key = random.Random(seed), bytes(random.Random(f'key-{seed}').randrange(256) for _ in range(32))
    horses = [_horse(rng, i) for i in range(HORSES)]
    jockeys = [{'id': f'{1000 + i:05}', 'skill': rng.gauss(0, 1)} for i in range(JOCKEYS)]
    trainers = [{'id': f'{5000 + i:05}', 'skill': rng.gauss(0, 1)} for i in range(TRAINERS)]
    dump = lambda value: json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    con = sqlite3.connect(path)
    races = 0
    with con:
        con.executescript(SCHEMA)
        for index, day in enumerate(_days()):
            for k in range(1, RACES_PER_DAY + 1):
                context, runners = _race(rng, horses, jockeys, trainers, day)
                rid = f'05{day[2:4]}{1 + index // 9}{1 + index % 9}{k:02}'
                off, reviewed = stamp(day, f'{9 + k // 2:02}{30 * (k % 2):02}'), review_release(day)
                con.execute(
                    'INSERT INTO races VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                    (rid, day, off, cutoff(day), off - 900, cutoff(day), off - 900, dump(context), dump({}), reviewed, reviewed),
                )
                con.execute('INSERT INTO expanded_race_ids VALUES(?,?)', (rid, rekey(key, legacy_token('race', rid))))
                for r in runners:
                    won = not r['scratched'] and r['finish'] == 1
                    settlement = {
                        'present': True,
                        'abnormal': '1' if r['scratched'] else '0',
                        'finish': '' if r['scratched'] else f'{r["finish"]:02}',
                        'win_payout_yen': int(10 * r['odds'] + 1e-6) * 10 if won else 0,
                        'final_odds': '' if r['scratched'] else f'{r["odds"]}',
                    }
                    late = {'market_win_odds': None if r['scratched'] else r['late_odds'], 'cancelled': r['scratched'], 'present': True}
                    con.execute(
                        'INSERT INTO entries VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (
                            *(rid, r['number'], r['horse']['id'], r['jockey']['id'], r['trainer']['id']),
                            *map(dump, (_pre(rng, day, r), late, _history(rng, context, r), {}, settlement, {})),
                            *(None, dump({}), reviewed, reviewed),
                        ),
                    )
                for r in runners:
                    if not r['scratched']:
                        r['horse'].update(last=date.fromisoformat(day), starts=r['horse']['starts'] + 1)
                        r['horse']['prize'] += {1: 1000, 2: 400, 3: 250, 4: 150, 5: 100}.get(r['finish'], 0)
                races += 1
        receipt = {'version': VERSION, 'status': 'ready', 'claim': 'fabricated archive; contains no real record'}
        metadata = {
            'dataset_fingerprint': f'{SYNTHETIC_VERSION}-seed-{seed}',
            'import_version': SYNTHETIC_VERSION,
            'anonymization_receipt': dump(receipt),
            'anonymization_private_key': key.hex(),
        }
        con.executemany('INSERT INTO metadata VALUES(?,?)', metadata.items())
    con.close()
    return {'races': races, 'window_races': len(WINDOW_DAYS) * RACES_PER_DAY}
