import uuid

from langgraph.types import Command

from src.scout import nodes, search_nodes
from src.scout.graph import build_graph
from src.scout.state import ClarityCheck
from tests.helpers import FakeSearch, make_posting, ok


def _run(monkeypatch, extra=None):
    monkeypatch.setattr(nodes, "run_clarity_llm", lambda s: ClarityCheck(is_clear=True))
    graph = build_graph()
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    graph.invoke({"role": "Data Analyst", "location": "Bangalore", **(extra or {})}, cfg)
    return graph, cfg


def _use_fake(monkeypatch, fn):
    fake = FakeSearch(fn)
    monkeypatch.setattr(search_nodes, "search_jobs", fake)
    return fake


def test_search_note_uses_singular_for_one_posting(monkeypatch):
    _use_fake(monkeypatch, lambda a: ok([make_posting(1, title=a["what"])]))
    graph, cfg = _run(monkeypatch)
    notes = " ".join(graph.get_state(cfg).values["run_notes"])
    assert "1 posting fetched" in notes
    assert "1 API call worked" in notes


def test_enough_postings_no_retry(monkeypatch):
    graph, cfg = _run(monkeypatch)
    values = graph.get_state(cfg).values
    assert values["retry_count"] == 0
    assert len(values["postings"]) == 20
    assert len(search_nodes.search_jobs.calls) == 1


def test_broadens_once_then_enough(monkeypatch):
    def fn(args):
        count = 5 if args["max_days_old"] < 60 else 30
        return ok([make_posting(i) for i in range(count)])

    _use_fake(monkeypatch, fn)
    graph, cfg = _run(monkeypatch)
    values = graph.get_state(cfg).values
    assert values["retry_count"] == 1
    assert len(values["postings"]) == 30
    assert values["search_plan"]["max_days_old"] == 60


def test_retries_used_up_continues_with_note(monkeypatch):
    _use_fake(monkeypatch, lambda a: ok([make_posting(i) for i in range(3)]))
    graph, cfg = _run(monkeypatch)
    snap = graph.get_state(cfg)
    assert snap.next == ()
    assert snap.values["retry_count"] == 2
    assert len(snap.values["postings"]) == 3
    assert any("continuing with what we have" in n for n in snap.values["run_notes"])
    assert len(search_nodes.search_jobs.calls) == 3


def test_api_failure_does_not_crash(monkeypatch):
    _use_fake(monkeypatch, lambda a: {"postings": [], "total_count": 0, "error": "HTTP 500"})
    graph, cfg = _run(monkeypatch)
    snap = graph.get_state(cfg)
    assert snap.next == ()
    assert snap.values["fetch_failed"] is True
    assert snap.values["retry_count"] == 0
    assert snap.values["fetch_errors"]
    assert snap.values["postings"] == []


def test_duplicates_across_pages_are_removed(monkeypatch):
    monkeypatch.setattr(
        search_nodes,
        "request_tool_calls",
        lambda plan, attempt: [{"what": "Data Analyst", "page": 1}, {"what": "Data Analyst", "page": 2}],
    )
    graph, cfg = _run(monkeypatch)
    assert len(graph.get_state(cfg).values["postings"]) == 20  # 40 fetched, 20 unique


def test_model_tool_failure_uses_default_calls(monkeypatch):
    def boom(plan, attempt):
        raise RuntimeError("model down")

    monkeypatch.setattr(search_nodes, "request_tool_calls", boom)
    graph, cfg = _run(monkeypatch)
    values = graph.get_state(cfg).values
    assert len(values["postings"]) == 20
    assert any("tool-calling failed" in n for n in values["run_notes"])


def test_plan_llm_failure_uses_default_plan(monkeypatch):
    def boom(state):
        raise RuntimeError("LLM down")

    monkeypatch.setattr(search_nodes, "run_plan_llm", boom)
    graph, cfg = _run(monkeypatch)
    values = graph.get_state(cfg).values
    assert values["search_plan"]["country"] == "in"  # guessed from "Bangalore"
    assert any("default plan" in n for n in values["run_notes"])


def test_plan_approval_pause_and_edit(monkeypatch):
    graph, cfg = _run(monkeypatch, {"require_plan_approval": True})
    snap = graph.get_state(cfg)
    assert snap.next == ("review_plan",)
    assert snap.tasks[0].interrupts[0].value["type"] == "approve_plan"

    graph.invoke(Command(resume={"location": "Pune", "max_days_old": 14}), cfg)
    snap = graph.get_state(cfg)
    assert snap.next == ()
    assert snap.values["search_plan"]["location"] == "Pune"
    assert snap.values["search_plan"]["max_days_old"] == 14
    assert any("edited" in n for n in snap.values["run_notes"])