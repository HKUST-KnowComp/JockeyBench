"""Checks that a feedback frame holds released outcomes only."""
import copy,json
from jockeybench.errors import Rejected
from jockeybench.clock import release, cutoff
from jockeybench.research.adaptive.model import PROMPT as PREDICTION_PROMPT
from jockeybench.research.adaptive.runner import verify_semantics as legacy_semantics
from .frame import PROTOCOL,SCHEMA,DOMAINS
EXPLANATION=("\nHistorical Research Experience\n"
 "These statistics summarize your previous research behavior and legally released outcomes.\n"
 "Use them as historical feedback when deciding how to research the current race.\n"
 "They are descriptive statistics, not causal guarantees.\n")
PROMPT=PREDICTION_PROMPT+EXPLANATION
FIELD='Historical Research Experience'

def validate_frame(frame,clock):
 if set(frame)!={'protocol','schema','through_day','current_day','rolling_history','trend'}:
  raise Rejected('Invalid experience frame envelope')
 if frame['protocol']!=PROTOCOL or frame['schema']!=SCHEMA:raise Rejected('Wrong experience protocol')
 if frame['through_day'] is not None and release(frame['through_day'])>clock:raise Rejected('Future experience in prediction')
 if frame['through_day'] is None:
  if frame['current_day'] is not None or frame['rolling_history'] is not None or frame['trend']:
   raise Rejected('Non-neutral initial experience')
 else:
  for part in ['current_day','rolling_history']:
   if set(frame[part]['areas'])!=set(DOMAINS):raise Rejected('Forbidden experience domain')


def verify_semantics(state):
 # First verify the real experience context, then reuse original evidence projection checks.
 s=copy.deepcopy(state)
 for t in s.get('llm_trajectory',[]):
  body=t['request']
  if body['messages'][0]['content']!=PROMPT:raise Rejected('Experience prompt changed')
  obs=json.loads(body['messages'][1]['content'])
  if obs.get('mode')!='prediction' or 'research_policy' in obs or FIELD not in obs:
   raise Rejected('Non-prediction or legacy policy context')
  validate_frame(obs[FIELD],cutoff(s['schedule'][0]['day']))
  if obs[FIELD]!=s['memory_before']:raise Rejected('Frozen experience changed')
  if any(k in obs for k in ('actual_result','daily_races','outcome')):raise Rejected('Outcome in prediction context')
  obs['research_policy']=obs.pop(FIELD)
  body['messages'][0]['content']=PREDICTION_PROMPT
  body['messages'][1]['content']=json.dumps(obs)
 result=legacy_semantics(s)
 result['experience_context']='PASS'
 return result
