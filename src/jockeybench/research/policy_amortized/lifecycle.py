"""The daily order: seal every race, release outcomes, build feedback, update the plan."""
import copy
from jockeybench.errors import Rejected
from jockeybench.clock import release
from jockeybench.research.experience.runner import validate_schedule

def coordinate(schedule,initial,arm,predict_one,release_day,make_feedback,update,emit):
    validate_schedule(schedule);active=copy.deepcopy(initial);history=[]
    for batch in schedule:
        policy=copy.deepcopy(active);day=batch['day'];emit('day_start',day=day,policy_hash=policy['policy_hash'])
        sealed=[]
        for race in batch['races']:
            sealed.append(predict_one(day,race,copy.deepcopy(policy)))
            emit('sealed',day=day,race_id=race,policy_hash=policy['policy_hash'])
        clock=release(day);emit('release_gate',day=day,clock=clock,races=batch['races'])
        rows=release_day(day,sealed,policy)
        frame=make_feedback(rows,history,day,policy,clock,batch['races'])
        if frame['day']!=day or frame['release_clock']!=clock:raise Rejected('Frame publication boundary')
        emit('frame_commit',day=day,frame_digest=frame['frame_digest'])
        history.extend(copy.deepcopy(rows))
        if arm=='adaptive_research_program':active=update(copy.deepcopy(policy),frame,clock)
        elif arm!='frozen_research_program':raise Rejected('Unknown arm')
        emit('day_complete',day=day,next_policy_hash=active['policy_hash'])
    return active,history
