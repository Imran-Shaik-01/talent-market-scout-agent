import uuid

from langgraph.types import Command

from src.scout import nodes
from src.scout.graph import build_graph
from src.scout.state import ClarityCheck


def _config():
    return {"configurable": {"thread_id": str(uuid.uuid4())}}


def test_clear_request_skips_pause(monkeypatch):
    monkeypatch.setattr(nodes, "run_clarity_llm", lambda s: ClarityCheck(is_clear=True))
    graph, cfg = build_graph(), _config()
    graph.invoke({"role": "Data Analyst", "location": "Bangalore"}, cfg)
    snap = graph.get_state(cfg)
    assert snap.next == ()
    assert snap.values["needs_clarification"] is False
    assert snap.values.get("qa_history", []) == []


def test_ambiguous_request_pauses_and_resumes(monkeypatch):
    def fake(state):
        if state.get("clarify_rounds", 0) == 0:
            return ClarityCheck(
                is_clear=False,
                questions=["Which type of engineer?", "Which city in Texas?"],
            )
        return ClarityCheck(is_clear=True, role="Software Engineer", location="Dallas, Texas")

    monkeypatch.setattr(nodes, "run_clarity_llm", fake)
    graph, cfg = build_graph(), _config()

    graph.invoke({"role": "Engineer", "location": "Texas"}, cfg)
    snap = graph.get_state(cfg)
    assert snap.next == ("ask_user",)  # paused here
    assert snap.tasks[0].interrupts[0].value["questions"] == [
        "Which type of engineer?",
        "Which city in Texas?",
    ]

    graph.invoke(Command(resume=["Software", "Dallas"]), cfg)  # same thread
    snap = graph.get_state(cfg)
    assert snap.next == ()
    assert snap.values["role"] == "Software Engineer"
    assert snap.values["location"] == "Dallas, Texas"
    assert snap.values["clarify_rounds"] == 1
    assert len(snap.values["qa_history"]) == 2


def test_vague_answers_stop_after_max_rounds(monkeypatch):
    monkeypatch.setattr(
        nodes,
        "run_clarity_llm",
        lambda s: ClarityCheck(is_clear=False, questions=["Which type?"]),
    )
    graph, cfg = build_graph(), _config()
    graph.invoke({"role": "Engineer", "location": "Texas"}, cfg)
    for _ in range(nodes.MAX_CLARIFY_ROUNDS):
        assert graph.get_state(cfg).next == ("ask_user",)
        graph.invoke(Command(resume=["not sure"]), cfg)
    snap = graph.get_state(cfg)
    assert snap.next == ()
    assert any("limit" in n.lower() for n in snap.values["run_notes"])


def test_llm_failure_uses_rule_based_fallback(monkeypatch):
    def boom(state):
        raise RuntimeError("LLM down")

    monkeypatch.setattr(nodes, "run_clarity_llm", boom)
    graph, cfg = build_graph(), _config()
    graph.invoke({"role": "Engineer", "location": "Texas"}, cfg)
    snap = graph.get_state(cfg)
    assert snap.next == ("ask_user",)
    assert any("fallback" in n for n in snap.values["run_notes"])


def test_route_after_clarity():
    assert nodes.route_after_clarity({"needs_clarification": True}) == "ask_user"
    assert nodes.route_after_clarity({"needs_clarification": False}) == "plan_search"
    assert nodes.route_after_clarity({}) == "plan_search"


def test_normalise_answers():
    assert nodes._normalise_answers("software", 1) == ["software"]
    assert nodes._normalise_answers(["a"], 2) == ["a", "(no answer)"]
    assert nodes._normalise_answers(None, 2) == ["(no answer)", "(no answer)"]
    assert nodes._normalise_answers(["", "b"], 2) == ["(no answer)", "b"]

def test_blank_answer_retains_original_request(monkeypatch):
    import src.scout.nodes as nodes_module

    # Replace interrupt() so the node runs without a paused graph (undone after the test).
    monkeypatch.setattr(nodes_module, "interrupt", lambda payload: ["Software", ""])
    state = {"clarifying_questions": ["Which engineer?", "Which city?"], "clarify_rounds": 0}
    update = nodes_module.ask_user(state)
    assert update["clarifying_answers"] == ["Software", "(no answer)"]
    notes = update["run_notes"]
    assert any("original request was retained" in n and "Which city?" in n for n in notes)
    assert not any(n.startswith("Assumption:") and "Which engineer?" in n for n in notes)
