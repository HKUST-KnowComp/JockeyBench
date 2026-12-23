import json
import os
from jockeybench.errors import Rejected
from jockeybench.scoring import validate
from jockeybench.research.runner import query_arguments


def redact(value):
    secret = os.environ.get("DEEPINFRA_API_KEY", "")
    if isinstance(value, str):
        return value.replace(secret, "<redacted>") if secret else value
    if isinstance(value, list):
        return [redact(x) for x in value]
    if isinstance(value, dict):
        return {redact(k): redact(v) for k, v in value.items()}
    return value


def action_tools(numbers, submit_only=False):
    def tool(name, description, properties, required):
        return {"type": "function", "function": {"name": name, "description": description,
                "parameters": {"type": "object", "properties": properties,
                               "required": required, "additionalProperties": False}}}
    submit = tool("submit", "Seal final full ranking and probabilities for the current race.",
                  {"ranking": {"type": "array", "items": {"type": "string", "enum": numbers},
                               "minItems": len(numbers), "maxItems": len(numbers)},
                   "probabilities": {"type": "object", "properties": {
                       n: {"type": "number", "minimum": 0, "maximum": 1} for n in numbers},
                       "required": numbers, "additionalProperties": False}},
                  ["ranking", "probabilities"])
    if submit_only:
        return [submit]
    return [tool("form", "Paid pre-race recent historical form for this race's runners.",
                 {"k": {"type": "integer", "minimum": 1, "maximum": 5}}, ["k"]),
            tool("connections", "Paid as-of jockey/trainer counts for current runners.", {}, []),
            tool("card", "Paid full permitted current card, including training and other facts omitted from basic card.", {}, []),
            submit]


def parse_action(message, numbers, race, submit_only=False):
    calls = message.get("tool_calls") or []
    if len(calls) != 1:
        raise Rejected("Expected exactly one native action")
    call = calls[0]["function"]
    name = call["name"]
    try:
        args = json.loads(call["arguments"], parse_constant=lambda x: (_ for _ in ()).throw(ValueError()))
    except (ValueError, TypeError):
        raise Rejected("Action arguments must be finite JSON") from None
    if not isinstance(args, dict):
        raise Rejected("Action arguments must be an object")
    if name == "submit":
        if set(args) != {"ranking", "probabilities"}:
            raise Rejected("submit requires exactly ranking and probabilities")
        return {"type": "submit", "prediction": validate(args, numbers)}
    if submit_only:
        raise Rejected("Only submit is available")
    action = {"type": "query", "tool": name, "arguments": args}
    query_arguments(action, race)
    if name == "form" and set(args) != {"k"}:
        raise Rejected("form requires k")
    return action


def cost_record(result, request_id):
    usage = result.get("usage") or {}
    def token(key):
        v = usage.get(key)
        return v if type(v) is int and 0 <= v <= 10**9 else None
    return {"request_id": request_id, "prompt_tokens": token("prompt_tokens"),
            "completion_tokens": token("completion_tokens")}
