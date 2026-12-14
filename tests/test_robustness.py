import uuid

import pytest
from langgraph.types import Command

from scripts.try_graph import parse_edits
from src.scout import llm, nodes
from src.scout.graph import build_graph
from src.scout.planning import guess_country
from src.scout.state import ClarityCheck


def test_is_rate_limit():
    class GoogleRateLimitError(Exception):
        pass

    assert llm.is_rate_limit(RuntimeError("429 RESOURCE_EXHAUSTED"))
    assert llm.is_rate_limit(GoogleRateLimitError("slow down"))
    assert not llm.is_rate_limit(ValueError("bad schema"))


def test_call_with_retry_recovers(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("429 rate limit")
        return "ok"

    assert llm.call_with_retry(flaky) == "ok"
    assert calls["n"] == 3


def test_call_with_retry_does_not_retry_other_errors(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = {"n": 0}

    def bad():
        calls["n"] += 1
        raise ValueError("bad schema")

    with pytest.raises(ValueError):
        llm.call_with_retry(bad)
    assert calls["n"] == 1


def test_rule_fallback_uses_first_answer_for_vague_role():
    state = {"role": "Engineer", "location": "Texas", "clarify_rounds": 1,
             "clarifying_answers": ["Chemical"]}
    check = nodes.rule_based_check(state)
    assert check.is_clear and check.role == "Chemical Engineer"
    state["clarifying_answers"] = ["not sure at all really yes"]
    assert nodes.rule_based_check(state).role is None


def test_final_round_still_applies_answers(monkeypatch):
    def fake(state):
        if state.get("clarify_rounds", 0) < nodes.MAX_CLARIFY_ROUNDS:
            return ClarityCheck(is_clear=False, questions=["More?"])
        return ClarityCheck(is_clear=True, role="Chemical Engineer", location="Houston, Texas")

    monkeypatch.setattr(nodes, "run_clarity_llm", fake)
    graph = build_graph()
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    graph.invoke({"role": "Engineer", "location": "Texas"}, cfg)
    for _ in range(nodes.MAX_CLARIFY_ROUNDS):
        graph.invoke(Command(resume=["x"]), cfg)
    values = graph.get_state(cfg).values
    assert values["role"] == "Chemical Engineer"
    assert any("limit" in n.lower() for n in values["run_notes"])


def test_indian_cities_map_to_india():
    for place in ["Mysore", "Karnataka", "Kochi", "Coimbatore"]:
        assert guess_country(place) == "in"


def test_parse_edits_accepts_field_names():
    assert parse_edits("max_days_old = 100") == {"max_days_old": "100"}
    assert parse_edits("days=14; location=Pune") == {"max_days_old": "14", "location": "Pune"}
    assert parse_edits("nonsense") == {}