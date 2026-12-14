import json
import time

from fastapi.testclient import TestClient

from src.api.main import create_app
from src.scout import nodes
from src.scout.state import ClarityCheck

LABELS = ("Favourable", "Competitive", "Hard to fill")


def wait_for(client, run_id, states, timeout=15):
    """Poll until the background run reaches one of the requested states."""
    end = time.time() + timeout
    data = {}
    while time.time() < end:
        data = client.get(f"/api/runs/{run_id}").json()
        if data["status"] in states:
            return data
        time.sleep(0.05)
    raise AssertionError(f"run stayed in '{data.get('status')}', wanted {states}")


def make_client(monkeypatch, clear=True, **kwargs):
    if clear:
        monkeypatch.setattr(nodes, "run_clarity_llm", lambda state: ClarityCheck(is_clear=True))
    return TestClient(create_app(**kwargs))


def ambiguous(monkeypatch):
    def fake(state):
        if state.get("clarify_rounds", 0) == 0:
            return ClarityCheck(is_clear=False, questions=["Which type of engineer?"])
        return ClarityCheck(
            is_clear=True,
            role="Software Engineer",
            location="Dallas, Texas",
        )

    monkeypatch.setattr(nodes, "run_clarity_llm", fake)


def start(client, **body):
    body.setdefault("role", "Data Analyst")
    body.setdefault("location", "Bangalore")
    response = client.post("/api/runs", json=body)
    assert response.status_code == 201
    return response.json()["run_id"]


def test_health(monkeypatch):
    data = make_client(monkeypatch).get("/api/health").json()
    assert data["status"] == "ok"
    assert "llm_paused" not in data
    assert {"llm_configured", "jobs_api_configured"} <= set(data)


def test_api_token_protects_run_routes(monkeypatch):
    monkeypatch.setenv("API_ACCESS_TOKEN", "test-token")
    client = make_client(monkeypatch)
    body = {"role": "Data Analyst", "location": "Bangalore"}
    assert client.post("/api/runs", json=body).status_code == 401
    response = client.post(
        "/api/runs",
        json=body,
        headers={"X-API-Token": "test-token"},
    )
    assert response.status_code == 201


def test_production_hides_api_docs(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("API_ACCESS_TOKEN", "a" * 32)
    client = TestClient(create_app())
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/").json()["docs"] is None


def test_plan_edits_are_bounded_by_schema(monkeypatch):
    client = make_client(monkeypatch)
    assert client.post(
        "/api/runs/not-a-run/resume",
        json={"plan_edits": {"target_postings": 501}},
    ).status_code == 422
    assert client.post(
        "/api/runs/not-a-run/resume",
        json={"plan_edits": {"title_variants": ["x"] * 6}},
    ).status_code == 422


def test_cors_allows_the_local_frontend(monkeypatch):
    response = make_client(monkeypatch).get(
        "/api/health",
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_blocks_unknown_sites(monkeypatch):
    response = make_client(monkeypatch).get(
        "/api/health",
        headers={"Origin": "https://evil.example"},
    )
    assert "access-control-allow-origin" not in response.headers


def test_empty_role_is_rejected(monkeypatch):
    client = make_client(monkeypatch)
    assert client.post("/api/runs", json={"role": "   ", "location": "x"}).status_code == 422
    assert client.post("/api/runs", json={"location": "x"}).status_code == 422


def test_unknown_run_is_404(monkeypatch):
    client = make_client(monkeypatch)
    assert client.get("/api/runs/nope").status_code == 404
    assert client.post("/api/runs/nope/resume", json={"answers": ["x"]}).status_code == 404


def test_too_many_runs_is_429(monkeypatch):
    client = make_client(monkeypatch, max_concurrent_runs=0)
    assert client.post(
        "/api/runs",
        json={"role": "Data Analyst", "location": "Bangalore"},
    ).status_code == 429


def test_clear_request_finishes_with_a_brief(monkeypatch):
    client = make_client(monkeypatch)
    run_id = start(client)
    data = wait_for(client, run_id, {"done", "error"})
    assert data["status"] == "done" and data["error"] is None
    assert data["pause"] is None
    brief = data["result"]["brief"]
    assert brief["hiring_outlook"]["label"] in LABELS
    assert data["result"]["brief_markdown"].startswith("# Talent Market Brief")
    assert data["result"]["analysis"]["postings_analysed"] == 20
    nodes_seen = [event["node"] for event in data["events"]]
    assert "plan_search" in nodes_seen and "write_brief" in nodes_seen
    assert data["events"][0]["id"] == 1
    assert data["events"][-1]["type"] == "done"


def test_events_can_be_read_in_parts(monkeypatch):
    client = make_client(monkeypatch)
    run_id = start(client)
    data = wait_for(client, run_id, {"done"})
    last = data["last_event_id"]
    assert last == len(data["events"])
    again = client.get(f"/api/runs/{run_id}?after={last}").json()
    assert again["events"] == []
    half = client.get(f"/api/runs/{run_id}?after=2").json()
    assert [event["id"] for event in half["events"]] == list(range(3, last + 1))


def test_downloads(monkeypatch):
    client = make_client(monkeypatch)
    run_id = start(client)
    wait_for(client, run_id, {"done"})
    json_response = client.get(f"/api/runs/{run_id}/brief.json")
    assert json_response.status_code == 200
    assert "attachment" in json_response.headers["content-disposition"]
    assert json.loads(json_response.text)["hiring_outlook"]["label"] in LABELS
    markdown_response = client.get(f"/api/runs/{run_id}/brief.md")
    assert markdown_response.status_code == 200
    assert markdown_response.text.startswith("# Talent Market Brief")
    csv_response = client.get(f"/api/runs/{run_id}/postings.csv")
    assert csv_response.status_code == 200
    assert csv_response.headers["content-type"].startswith("text/csv")
    assert "salary_is_predicted" in csv_response.text


def test_csv_formula_cells_are_neutralized():
    from src.api.main import _csv_value

    assert _csv_value("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert _csv_value("Data Analyst") == "Data Analyst"


def test_ambiguous_request_pauses_then_resumes(monkeypatch):
    ambiguous(monkeypatch)
    client = make_client(monkeypatch, clear=False)
    run_id = start(client, role="Engineer", location="Texas")

    paused = wait_for(client, run_id, {"waiting", "done", "error"})
    assert paused["status"] == "waiting"
    assert paused["pause"] == {
        "type": "clarify",
        "questions": ["Which type of engineer?"],
    }
    assert paused["result"] is None
    assert client.get(f"/api/runs/{run_id}/brief.json").status_code == 409

    response = client.post(
        f"/api/runs/{run_id}/resume",
        json={"answers": ["Software"]},
    )
    assert response.status_code == 200
    done = wait_for(client, run_id, {"done", "error"})
    assert done["status"] == "done"
    assert done["result"]["brief"]["role"] == "Software Engineer"
    assert done["result"]["brief"]["run_notes"]["questions_and_answers"] == [
        "Q: Which type of engineer? | A: Software"
    ]


def test_resume_needs_answers(monkeypatch):
    ambiguous(monkeypatch)
    client = make_client(monkeypatch, clear=False)
    run_id = start(client, role="Engineer", location="Texas")
    wait_for(client, run_id, {"waiting"})
    assert client.post(f"/api/runs/{run_id}/resume", json={}).status_code == 422
    assert client.post(
        f"/api/runs/{run_id}/resume",
        json={"answers": ["a", "b", "c", "d"]},
    ).status_code == 422
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "waiting"
    client.post(f"/api/runs/{run_id}/resume", json={"answers": ["Software"]})
    wait_for(client, run_id, {"done"})


def test_resume_when_not_waiting_is_409(monkeypatch):
    client = make_client(monkeypatch)
    run_id = start(client)
    wait_for(client, run_id, {"done"})
    assert client.post(
        f"/api/runs/{run_id}/resume",
        json={"answers": ["x"]},
    ).status_code == 409


def test_plan_approval_pause_with_edits(monkeypatch):
    client = make_client(monkeypatch)
    run_id = start(client, require_plan_approval=True)
    paused = wait_for(client, run_id, {"waiting", "done", "error"})
    assert paused["status"] == "waiting"
    assert paused["pause"]["type"] == "approve_plan"
    assert paused["pause"]["plan"]["country"] == "in"

    client.post(
        f"/api/runs/{run_id}/resume",
        json={"plan_edits": {"max_days_old": 14}},
    )
    done = wait_for(client, run_id, {"done", "error"})
    assert done["status"] == "done"
    assert any("edited" in note for note in done["result"]["run_notes"])


def test_plan_approval_without_edits_approves(monkeypatch):
    client = make_client(monkeypatch)
    run_id = start(client, require_plan_approval=True)
    wait_for(client, run_id, {"waiting"})
    client.post(f"/api/runs/{run_id}/resume", json={})
    done = wait_for(client, run_id, {"done", "error"})
    assert done["status"] == "done"
    assert any("approved" in note for note in done["result"]["run_notes"])
