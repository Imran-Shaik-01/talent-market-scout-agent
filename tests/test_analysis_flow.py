import uuid

from langgraph.types import Send

from src.scout import analysis_nodes, nodes, search_nodes
from src.scout.graph import build_graph
from src.scout.state import BatchSkills, ClarityCheck, PostingSkills
from tests.helpers import FakeSearch, make_posting, ok


def _run(monkeypatch, fn):
    """Run the whole graph. `fn` is the fake jobs API."""
    monkeypatch.setattr(nodes, "run_clarity_llm", lambda s: ClarityCheck(is_clear=True))
    monkeypatch.setattr(search_nodes, "search_jobs", FakeSearch(fn))
    graph = build_graph()
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    graph.invoke({"role": "Data Analyst", "location": "Bangalore"}, cfg)
    return graph.get_state(cfg)


def _postings(n, **extra):
    out = []
    for i in range(n):
        p = make_posting(i)
        p.update(extra)
        out.append(p)
    return out


def test_split_into_batches():
    batches = analysis_nodes.make_batches([{}] * 250, 100)
    assert [len(b) for b in batches] == [100, 100, 50]
    assert analysis_nodes.make_batches([], 100) == []


def test_route_to_batches_sends_one_task_per_batch():
    sends = analysis_nodes.route_to_batches({"role": "x", "postings": [{}] * 250})
    assert all(isinstance(s, Send) for s in sends)
    assert [s.node for s in sends] == ["analyse_batch"] * 3
    assert [s.arg["batch_id"] for s in sends] == [0, 1, 2]
    assert [len(s.arg["postings"]) for s in sends] == [100, 100, 50]
    assert analysis_nodes.route_to_batches({"postings": []}) == "merge_analysis"


def test_big_run_uses_parallel_batches(monkeypatch):
    seen = []

    def fake_llm(role, postings):
        seen.append(len(postings))
        return BatchSkills(
            postings=[PostingSkills(index=i, skills=["SQL", "Excel"]) for i in range(len(postings))]
        )

    monkeypatch.setattr(analysis_nodes, "run_skill_llm", fake_llm)
    postings = _postings(130, salary_min=600_000, salary_max=800_000)
    snap = _run(monkeypatch, lambda a: ok(postings))
    a = snap.values["analysis"]
    assert snap.next == ()
    assert sorted(seen) == [30, 100]
    assert a["postings_analysed"] == 130 and a["batches"] == 2
    assert a["skills"]["top"][0]["count"] == 130
    assert a["compensation"]["median"] == 700_000
    assert a["compensation"]["share_with_pay"] == 1.0
    assert a["compensation"]["currency"] == "INR"  # country 'in' (Bangalore)


def test_llm_failure_uses_keyword_fallback(monkeypatch):
    calls = []

    def boom(role, postings):
        calls.append(1)
        raise RuntimeError("LLM down")

    monkeypatch.setattr(analysis_nodes, "run_skill_llm", boom)
    postings = _postings(20, description="We need SQL and Power BI.")
    snap = _run(monkeypatch, lambda a: ok(postings))
    a = snap.values["analysis"]
    assert snap.next == ()
    assert len(calls) == 2  # one batch, one retry
    assert a["skills"]["extraction"]["keyword_fallback_postings"] == 20
    assert {s["skill"] for s in a["skills"]["top"]} >= {"SQL", "Power BI"}
    assert any("keyword fallback" in n for n in snap.values["run_notes"])


def test_partial_llm_output_is_filled_by_fallback(monkeypatch):
    def partial(role, postings):
        return BatchSkills(postings=[
            PostingSkills(index=0, skills=["Tableau"]),
            PostingSkills(index=0, skills=["Ignored duplicate"]),
            PostingSkills(index=99, skills=["Out of range"]),
        ])

    monkeypatch.setattr(analysis_nodes, "run_skill_llm", partial)
    postings = _postings(20, description="Python required")
    snap = _run(monkeypatch, lambda a: ok(postings))
    a = snap.values["analysis"]
    counts = {s["skill"]: s["count"] for s in a["skills"]["top"]}
    assert counts["Tableau"] == 1
    assert counts["Python"] == 19
    assert "Ignored Duplicate" not in counts and "Out Of Range" not in counts
    assert a["skills"]["extraction"]["keyword_fallback_postings"] == 19


def test_single_pay_notes_use_singular():
    state = {
        "postings": [
            {"id": "1", "salary_min": 40, "salary_max": 50, "currency": "USD", "salary_is_predicted": False},
            {"id": "2", "salary_min": 2, "salary_max": 3, "currency": "USD", "salary_is_predicted": False},
            {"id": "3", "salary_min": 70_000, "salary_max": 90_000, "currency": "USD", "salary_is_predicted": True},
        ],
        "search_plan": {"country": "us"},
        "currency": "USD",
        "batch_results": [{"batch_id": 0, "size": 3, "rows": [], "fallback_used": 0}],
        "retry_count": 0,
        "fetch_failed": False,
        "fetch_errors": [],
        "variant_totals": {},
    }
    notes = analysis_nodes.merge_analysis(state)["run_notes"]
    assert "1 posting only had an estimated salary from Adzuna; it is left out of the pay figures." in notes
    assert "1 posting had a salary value that looked wrong and was dropped." in notes
    assert "1 salary was converted to annual (hourly x 2080, monthly x 12)." in notes
    assert any(n.startswith("Analysed 3 postings in 1 batch;") for n in notes)


def test_no_postings_gives_empty_analysis(monkeypatch):
    snap = _run(monkeypatch, lambda a: ok([]))
    a = snap.values["analysis"]
    assert snap.next == ()
    assert snap.values["retry_count"] == 2
    assert a["postings_analysed"] == 0
    assert a["skills"]["top"] == []
    assert a["compensation"]["median"] is None and a["compensation"]["share_with_pay"] == 0.0


def test_api_failure_gives_empty_analysis(monkeypatch):
    snap = _run(monkeypatch, lambda a: {"postings": [], "total_count": 0, "error": "HTTP 500"})
    a = snap.values["analysis"]
    assert snap.next == ()
    assert snap.values["fetch_failed"] is True
    assert a["postings_analysed"] == 0 and a["search"]["fetch_failed"] is True