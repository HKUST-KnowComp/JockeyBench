"""Versioned usage metadata; policy provenance never stands in for session cost."""
import copy

PROTOCOL = 'policy-session-usage-v1'


def summarize(state, scope, session=None, finish_received=False):
    outputs = state.get('model_outputs', [])
    requests = state.get('llm_trajectory', [])
    attempts = state.get('provider_attempts', [])
    latencies = [r['logical_request_elapsed_seconds'] for r in requests
                 if r.get('logical_request_elapsed_seconds') is not None]
    cost = sum(o.get('cost_usd') or 0 for o in outputs)
    return {
        'accounting_protocol': PROTOCOL, 'scope': scope, 'session': session,
        'finish_received': finish_received,
        'logical_requests': len(requests), 'provider_attempts': len(attempts),
        'input_tokens': sum(o.get('prompt_tokens') or 0 for o in outputs),
        'output_tokens': sum(o.get('completion_tokens') or 0 for o in outputs),
        'estimated_cost_usd': cost, 'cost_usd': cost,
        'unknown_cost_outputs': sum(o.get('cost_usd') is None for o in outputs),
        'failed_attempts': sum(a['status'] != 'complete' for a in attempts),
        'logical_request_latencies_seconds': latencies,
    }


def capture_session(state, role, session, finish_received):
    value = summarize(state, 'complete_session', session, finish_received)
    value['termination'] = 'finish' if finish_received else 'terminated_without_finish'
    state[role + '_session_usage'] = copy.deepcopy(value)
    return value
