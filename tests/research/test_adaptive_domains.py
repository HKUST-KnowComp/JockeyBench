"""Offline tests only: in-memory fixture, no credentials/provider requests."""

import json

import pytest

from jockeybench.errors import Rejected
from jockeybench.ledger import reconcile
from jockeybench.research.adaptive import domains as d


def message(name, args):
    return {"tool_calls": [{"function": {"name": name, "arguments": json.dumps(args)}}]}


def race(run):
    return run.state["schedule"][0]["races"][0]


@pytest.mark.parametrize(
    "name,args",
    [
        ("get_recent_history", {"horse_number": "99"}),
        ("get_training", {"horse_number": "01", "race_id": "future"}),
        ("get_provider_signals", {"horse_number": "01"}),
        ("get_reference_odds", {}),
        ("get_track_context", {"horse_number": "01"}),
    ],
)
def test_action_boundary(name, args):
    with pytest.raises(Rejected):
        d.parse(message(name, args), ["01"], "race")


def test_single_horse_history_original_cost_and_dedup(run):
    a = {"type": "query", "domain": "recent_history", "horse_number": "01"}
    view, cost, _, _ = d.fetch(run, a, race(run))
    assert len(view["starts"]) == 2
    assert all(x["values"]["finish"] == 1 for x in view["starts"])
    assert "SECRET" not in json.dumps(view) and "odds" not in json.dumps(view)
    assert cost["data_micro"] > 0
    _, repeat, _, _ = d.fetch(run, a, race(run))
    assert repeat["repeat"] and repeat["data_micro"] == 0 and repeat["call_micro"] == 250000
    reconcile(run.state)


def test_training_narrows_horse_but_keeps_original_batch_fee(run):
    a = {"type": "query", "domain": "training", "horse_number": "03"}
    view, cost, _, _ = d.fetch(run, a, race(run))
    assert view["horse_number"] == "03" and view["training"]["early_time"] == 123
    assert cost["charged_cells"] > len(view["training"])
    a["horse_number"] = "04"
    view2, repeat, _, _ = d.fetch(run, a, race(run))
    assert view2["horse_number"] == "04" and repeat["repeat"]


def test_condition_statistics_are_bounded_and_missing_not_imputed(run):
    view, _, _, _ = d.fetch(run, {"type": "query", "domain": "condition_stats", "horse_number": "01"}, race(run))
    assert view["sample_starts"] == 2 and view["labelled_starts"] == 2
    assert sum(x["wins"] for x in view["groups"]) == 2
    a = {"domain": "condition_stats", "horse_number": "01"}
    empty = d.project(a, {"examples": []})
    assert empty["groups"] == [] and empty["labelled_starts"] == 0


def test_results_stay_closed_before_release(run):
    with pytest.raises(Rejected):
        run.service.call("results", {"race_id": race(run)})
