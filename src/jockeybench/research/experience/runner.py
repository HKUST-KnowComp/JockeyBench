"""Schedule validation."""

from jockeybench.errors import Rejected
from jockeybench.clock import cutoff, release


def validate_schedule(days):
    seen = set()
    for i, batch in enumerate(days):
        if not batch['races'] or (i and release(days[i-1]['day']) > cutoff(batch['day'])):
            raise Rejected('Empty day or invalid day chronology')
        for race in batch['races']:
            if race in seen:
                raise Rejected('Duplicate race')
            seen.add(race)
    if not seen:
        raise Rejected('Empty schedule')
    return len(seen)
