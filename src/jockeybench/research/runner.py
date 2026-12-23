"""Basic card, sealing and settlement of a race on the shared engine."""
from jockeybench.errors import Rejected
from jockeybench.clock import release
from jockeybench.protocol.service import Service as EconomicService
from jockeybench.scoring import validate, score as economic_score, revenue_components
from jockeybench.ledger import book, micro

TOOLS = {"card", "form", "connections"}


class ActiveService(EconomicService):
    # Worker returns an action. Only the trusted outer loop may execute it.
    # Original service validation/receipts reject any direct worker SDK calls.
    read_tools = frozenset()


def basic_card(card):
    """Narrow an already metered card; do not silently reveal training/form."""
    return {
        "race_id": card["race_id"], "day_index": card["day_index"],
        "feature_asof": card["feature_asof"],
        "facts": {k: card["facts"].get(k) for k in ("distance", "surface", "direction", "venue")},
        "runners": [{"number": r["number"],
                     "facts": {k: r["facts"].get(k) for k in ("draw", "sex", "carried_weight_tenths_kg")},
                     "announced_cancelled": r.get("announced_cancelled")} for r in card["runners"]]}


def query_arguments(action, race):
    if not isinstance(action, dict) or set(action) != {"type", "tool", "arguments"} or action["type"] != "query":
        raise Rejected("Expected one query action")
    tool, args = action["tool"], action["arguments"]
    if not isinstance(tool, str) or tool not in TOOLS or not isinstance(args, dict):
        raise Rejected("Only card, form and connections queries are available")
    allowed = {"k"} if tool == "form" else set()
    if set(args) - allowed:
        raise Rejected("Only the current race may be queried; unsupported arguments")
    if tool == "form" and (type(args.get("k", 3)) is not int or not 1 <= args.get("k", 3) <= 5):
        raise Rejected("form k must be an integer from 1 to 5")
    return tool, {"race_id": race, **args}


def seal(run, race, action, entrants):
    if not isinstance(action, dict) or set(action) != {"type", "prediction"} or action["type"] != "submit":
        raise Rejected("Expected one submit action with ranking and probabilities")
    prediction = validate(action["prediction"], entrants)
    receipt = run.service.seal_prediction(race, prediction)
    run.state["submissions"][race].update(strategy=None, delivery="active_research", format_fallback=False)
    run.persist()
    return receipt


def settle(run, race, day):
    """Use the original scorer and ledger; only lifecycle orchestration is new."""
    state = run.state
    if race not in state["submissions"]:
        raise Rejected("Cannot settle before sealing")
    state.update(phase="settle", clock=release(day))
    value = economic_score(state["submissions"][race]["prediction"],
                           run.source.settlements(race), run.config.tariff,
                           delivery="active_research")
    value["format_fallback"] = False
    for category in ("revenue_log", "revenue_hit"):
        book(state, category + ":" + race, category, micro(value[category + "_yen"] or 0), race_id=race)
    state["scores"][race] = value
    state["feedback"][race] = {"status": value["status"], "revenue_yen": value["score_revenue_yen"],
                               **revenue_components(value)}
    state["release_ledger"][race] = release(day)
    state.update(completed=True, phase="completed")
    state["source_verified_after"] = run.source.manifest()
    if state["source_verified_after"] != state["binding"]["source"]:
        raise Rejected("Source changed")
    run.persist()
