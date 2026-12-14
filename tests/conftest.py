import pytest

from src.scout import analysis_nodes, brief_nodes, llm, search_nodes
from src.scout.state import BatchSkills, BriefDraft, PostingSkills, SearchPlan
from tests.helpers import FakeSearch, make_posting, ok


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    llm.reset_pause()
    monkeypatch.setattr(
        search_nodes,
        "run_plan_llm",
        lambda s: SearchPlan(title_variants=[s["role"]], location=s["location"], country="us", target_postings=50),
    )
    monkeypatch.setattr(
        search_nodes,
        "request_tool_calls",
        lambda plan, attempt: [{"what": plan.title_variants[0], "page": 1}],
    )
    fake = FakeSearch(lambda a: ok([make_posting(i, title=a["what"]) for i in range(20)]))
    monkeypatch.setattr(search_nodes, "search_jobs", fake)
    monkeypatch.setattr(
        analysis_nodes,
        "run_skill_llm",
        lambda role, postings: BatchSkills(
            postings=[PostingSkills(index=i, skills=["SQL", "Excel"]) for i in range(len(postings))]
        ),
    )
    monkeypatch.setattr(
        brief_nodes,
        "run_brief_llm",
        lambda facts, titles: BriefDraft(
            summary="Demand looks steady for this role. Pay is stated in some postings.",
            job_title=titles[0] if titles else "Data Analyst",
        ),
    )
