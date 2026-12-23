"""Audit that every recorded observation is the projection of its priced response."""
import json
from jockeybench.errors import Rejected
from jockeybench.clock import release
from jockeybench.canonical import digest
from .model import PROMPT
from .domains import project, backend


class SafetyLimit(Exception): pass


def verify_semantics(s):
    ops={a["operation"]:a for a in s["audit"]}
    events={e["evidence_id"]:e for e in s.get("active_trace",[]) if e.get("evidence_id")}
    for p in s.get("semantic_provenance",[]):
        row=ops[p["service_operation"]];event=events[p["evidence_id"]]
        name,args=backend(event["action"],s["schedule"][0]["races"][0])
        if p["backend_tool"]!=name or p["backend_arguments"]!=args or row["tool"]!=name or row["arguments"]!=args:
            raise Rejected("Horse/domain backend binding changed")
        if row["response_digest"]!=digest(p["backend_response"]) or p["response_digest"]!=row["response_digest"]:
            raise Rejected("Backend evidence digest changed")
        view=project(event["action"],p["backend_response"])
        if digest(view)!=p["semantic_view_digest"] or digest(view)!=event["observation_digest"]:
            raise Rejected("Semantic projection changed")
        if event["cost"]!=row["_cost"]: raise Rejected("Semantic cost receipt changed")
    requests=s.get("llm_trajectory",[])
    for t in requests:
        body=t["request"]
        if body["messages"][0]["content"]!=PROMPT:
            raise Rejected("Frozen prompt changed")
        obs=json.loads(body["messages"][1]["content"])
        if obs["mode"]=="prediction":
            if obs["research_policy"]!=s["memory_before"]: raise Rejected("Memory input changed")
            if "actual_result" in obs: raise Rejected("Future result in prediction observation")
        elif obs["mode"]=="reflection":
            if s["policy_reflection"]["clock"]<release(s["schedule"][0]["day"]):
                raise Rejected("Early reflection")
    return {"semantic_projections":"PASS","frozen_prompt_memory":"PASS",
            "evidence_records":len(s.get("semantic_provenance",[]))}
