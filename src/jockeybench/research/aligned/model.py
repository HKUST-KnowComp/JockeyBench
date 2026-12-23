"""Request size limit, provider settings and the repair instruction."""
from jockeybench.errors import Rejected
from jockeybench.canonical import packed
from jockeybench.research.experience.model import PROMPT as LEGACY_PROMPT
from .specification import PROFILE

OLD_CONSTRAINT = ('Engineering safety ceilings: 40 total model turns, '
                  '30 minutes per race and a provider spend threshold.')
NEW_CONSTRAINT = ('Engineering safety ceilings: 40 total model turns per race, '
                  'a 262144-byte serialized request limit, '
                  'and the existing per-race provider spend threshold. '
                  'There is no cumulative per-race wall-clock deadline.')
assert LEGACY_PROMPT.count(OLD_CONSTRAINT) == 1
PROMPT = LEGACY_PROMPT.replace(OLD_CONSTRAINT, NEW_CONSTRAINT)
FINALIZATION_INSTRUCTION = ('\nResearch is now closed.\n\n'
    'Using only the race information and evidence already available in this '
    'request, submit the final prediction for this race.\n\n'
    'No further research tools are available.\n'
    'Return exactly one valid native submit action.\n')

class ContextLimit(Rejected):
    pass

def guard_body(body):
    size = len(packed(body))
    if size > PROFILE['request_body_limit_bytes']:
        raise ContextLimit('context_limit')
    return size

def validate_settings(raw):
    from jockeybench.research.profile import provider_settings
    return provider_settings(raw)
