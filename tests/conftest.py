import pytest

from src.scout import search_nodes
from src.scout.state import SearchPlan
from tests.helpers import FakeSearch, make_posting, ok


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(
        search_nodes,
        "run_plan_llm",
        lambda s: SearchPlan(title_variants=[s["role"]], location=s["location"], country="us"),
    )
    monkeypatch.setattr(
        search_nodes,
        "request_tool_calls",
        lambda plan, attempt: [{"what": plan.title_variants[0], "page": 1}],
    )
    fake = FakeSearch(lambda a: ok([make_posting(i, title=a["what"]) for i in range(20)]))
    monkeypatch.setattr(search_nodes, "search_jobs", fake)