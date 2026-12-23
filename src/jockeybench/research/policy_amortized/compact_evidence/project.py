"""Pure projection/encoding, with no service, database, provider or ledger access."""
import copy
from .schema import schema_fields, checked_keys, CompactIntegrityError


def model_visible_semantic_projection(full):
    checked_keys(full, ('schema', 'race_id', 'entrants', 'observations'), 'package')
    if set(full) != {'schema', 'race_id', 'entrants', 'observations'}:
        raise CompactIntegrityError('Incomplete evidence package')
    result = copy.deepcopy(full)
    fields = schema_fields()
    for item in result['observations']:
        checked_keys(item, ('domain', 'arguments', 'observation', 'provenance', 'receipt'), 'observation')
        checked_keys(item['arguments'], ('horse_number',), 'arguments')
        domain = item['domain']
        if domain not in ('track_context', 'recent_history', 'training', 'condition_stats'):
            raise CompactIntegrityError('Unapproved domain')
        checked_keys(item['observation'], fields[domain] + (('billing_scope',) if domain == 'training' else ()), domain)
        item.pop('provenance', None); item.pop('receipt', None)
        if domain == 'training':item['observation'].pop('billing_scope', None)
    return result
