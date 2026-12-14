import uuid
from datetime import datetime, timedelta, timezone

from src.scout import brief, brief_nodes, nodes, search_nodes
from src.scout.demand import demand_stats
from src.scout.graph import build_graph
from src.scout.salary import salary_stats
from src.scout.skills import count_skills
from src.scout.state import BriefDraft, ClarityCheck, MarketBrief
from tests.helpers import FakeSearch, make_posting, ok


def make_analysis(n=40, pay=True, retries=0, fetch_failed=False, skills_each=("SQL", "Excel")):
    """Build an analysis dict the same way merge_analysis does."""
    postings = []
    recent = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()  # always "fresh"
    for i in range(n):
        p = make_posting(i, company=f"Company {i % 30}")
        p["created"] = recent
        if pay:
            p["salary_min"], p["salary_max"], p["currency"] = 600_000 + i * 1000, 800_000 + i * 1000, "INR"
        postings.append(p)
    per_posting = [(p["id"], list(skills_each)) for p in postings]
    return postings, {
        "postings_analysed": n,
        "batches": 1,
        "demand": demand_stats(postings),
        "market_counts_by_title": {"Data Analyst": 194},
        "compensation": salary_stats(postings, "INR"),
        "skills": {"top": count_skills(per_posting, n), "postings_with_skills": n, "extraction": {}},
        "search": {
            "retries_used": retries,
            "fetch_failed": fetch_failed,
            "final_plan": {"max_days_old": 30, "title_variants": ["Data Analyst"]},
        },
    }


# ---------- confidence ----------
def test_confidence_thresholds():
    assert brief.confidence_for(30) == "High"
    assert brief.confidence_for(29) == "Medium"
    assert brief.confidence_for(10) == "Medium"
    assert brief.confidence_for(9) == "Low"
    assert brief.confidence_for(0) == "Low"


def test_mixed_evidence_drops_one_level():
    assert brief.confidence_for(50, mixed=True) == "Medium"
    assert brief.confidence_for(15, mixed=True) == "Low"
    assert brief.confidence_for(2, mixed=True) == "Low"


def test_pay_is_mixed_uses_spread():
    assert brief.pay_is_mixed({"median": 100, "p25": 50, "p75": 120})
    assert not brief.pay_is_mixed({"median": 100, "p25": 90, "p75": 110})
    assert not brief.pay_is_mixed({"median": None, "p25": None, "p75": None})


# ---------- insights ----------
def test_every_insight_has_a_tag_and_a_posting_count():
    _, analysis = make_analysis()
    insights = brief.build_insights(analysis)
    assert len(insights) >= 6
    for i in insights:
        assert i.confidence in ("High", "Medium", "Low")
        assert i.evidence_count >= 0
    volume = insights[0]
    assert volume.evidence_count == 40 and volume.confidence == "High"
    assert "Adzuna lists" not in volume.text  # API totals are loose keyword matches, so not shown


def test_no_pay_gives_disclosure_insight_but_no_pay_level():
    _, analysis = make_analysis(pay=False)
    texts = [i.text for i in brief.build_insights(analysis)]
    assert any("0 of 40 postings" in t for t in texts)
    assert not any("Median pay" in t for t in texts)


def test_empty_analysis_gives_one_low_insight():
    _, analysis = make_analysis(n=0)
    insights = brief.build_insights(analysis)
    assert len(insights) == 1
    assert insights[0].confidence == "Low" and insights[0].evidence_count == 0


# ---------- outlook ----------
def test_outlook_big_busy_market_is_hard_to_fill():
    _, analysis = make_analysis(n=60)  # 60 fresh postings from 30 employers
    analysis["market_counts_by_title"]["Data Analyst"] = 250
    out = brief.compute_outlook(analysis)
    assert out.label == "Hard to fill"
    assert "250 postings for the primary title" in out.reason
    assert "60% posted" in out.reason


def test_outlook_small_market_is_favourable():
    postings, analysis = make_analysis(n=20)  # 20 employers, small volume
    for p in postings:
        p["created"] = "2020-01-01T00:00:00Z"  # old postings: nobody is hiring right now
    analysis["demand"] = demand_stats(postings)
    analysis["market_counts_by_title"]["Data Analyst"] = 20
    assert brief.compute_outlook(analysis).label == "Favourable"


def test_outlook_uses_market_count_instead_of_sample_size():
    _, analysis = make_analysis(n=60)
    analysis["market_counts_by_title"]["Data Analyst"] = 40
    assert brief.compute_outlook(analysis).label == "Competitive"
    analysis["market_counts_by_title"]["Data Analyst"] = 10
    analysis["demand"]["recency"]["share_last_14_days"] = 0.1
    analysis["demand"]["employers"]["distinct"] = 5
    assert brief.compute_outlook(analysis).label == "Favourable"


def test_outlook_thin_or_failed_data_is_neutral():
    _, thin = make_analysis(n=5)
    assert brief.compute_outlook(thin).label == "Competitive"
    assert "too few" in brief.compute_outlook(thin).reason
    _, failed = make_analysis(n=0, fetch_failed=True)
    assert brief.compute_outlook(failed).label == "Competitive"


# ---------- recommendations ----------
def test_salary_band_comes_from_disclosed_pay():
    _, analysis = make_analysis()
    band = brief.build_salary_band(analysis["compensation"])
    assert band.currency == "INR" and band.period == "annual"
    assert band.low < band.median < band.high
    assert band.based_on_postings == 40


def test_salary_band_without_pay_says_so():
    _, analysis = make_analysis(pay=False)
    band = brief.build_salary_band(analysis["compensation"])
    assert band.median is None and "No posting disclosed pay" in band.note


def test_title_candidates_and_pick_title():
    postings = [{"title": "Data Analyst"}] * 3 + [{"title": "data analyst "}] + [{"title": "BI Analyst"}]
    cands = brief.title_candidates(postings)
    assert cands[0] == ("Data Analyst", 4)
    assert brief.pick_title("bi analyst", cands, "x")[0] == "BI Analyst"       # valid choice is kept
    assert brief.pick_title("Made Up Title", cands, "x")[0] == "Data Analyst"  # invalid -> most common
    assert brief.pick_title(None, [], "Data Analyst")[0] == "Data Analyst"     # no postings -> role


# ---------- warning ----------
def test_warning_cases():
    _, ok_analysis = make_analysis()
    assert "descriptions may be truncated" in brief.build_warning(ok_analysis)
    _, widened = make_analysis(retries=1)
    assert "broadened 1 time" in brief.build_warning(widened)
    _, thin = make_analysis(n=5, retries=2)
    assert "Only 5 relevant postings" in brief.build_warning(thin)
    _, failed = make_analysis(n=0, fetch_failed=True)
    assert "failed on every call" in brief.build_warning(failed)


# ---------- summary checks ----------
def test_check_summary_rules():
    facts = "40 relevant postings. Median pay is INR 700,000 per year. 14 days"
    assert brief.check_summary("We saw 40 postings. Median pay is INR 700,000.", facts) is None
    assert "1 sentence " in brief.check_summary("Only one sentence here.", facts)
    assert "sentences" in brief.check_summary("One. Two. Three. Four.", facts)
    assert "not in the facts" in brief.check_summary("We saw 99 postings. Pay is fine.", facts)
    assert "empty" in brief.check_summary("  ", facts)


def test_template_summary_is_two_to_three_sentences():
    _, analysis = make_analysis()
    outlook = brief.compute_outlook(analysis)
    text = brief.template_summary("Data Analyst", "Bangalore", analysis, outlook)
    assert 2 <= brief.count_sentences(text) <= 3
    _, empty = make_analysis(n=0)
    assert 2 <= brief.count_sentences(brief.template_summary("Data Analyst", "Bangalore", empty, outlook)) <= 3
    facts = brief.facts_text("Data Analyst", "Bangalore", brief.build_insights(analysis), outlook, None)
    assert brief.check_summary(text, facts) is None  # our own fallback passes our own check


# ---------- the write_brief node ----------
def _state(n=40, **kw):
    postings, analysis = make_analysis(n=n, **kw)
    return {
        "role": "Data Analyst",
        "location": "Bangalore",
        "postings": postings,
        "analysis": analysis,
        "qa_history": ["Q: Which city? | A: Bangalore"],
        "run_notes": ["Assumption: Whole city, not the state.", "40 relevant postings ready for analysis."],
    }


def test_write_brief_uses_good_llm_output(monkeypatch):
    monkeypatch.setattr(
        brief_nodes, "run_brief_llm",
        lambda facts, titles: BriefDraft(summary="Demand is steady. We analysed 40 postings.", job_title=titles[0]),
    )
    out = brief_nodes.write_brief(_state())
    b = MarketBrief(**out["brief"])  # the dict is a valid MarketBrief
    assert b.summary == "Demand is steady. We analysed 40 postings."
    assert b.recommendations.job_title == "Data Analyst"
    assert b.hiring_outlook.label in ("Favourable", "Competitive", "Hard to fill")
    assert b.run_notes.questions_and_answers == ["Q: Which city? | A: Bangalore"]
    assert b.run_notes.assumptions == []
    assert b.data_warning and "descriptions may be truncated" in b.data_warning
    assert all(not insight.evidence or len(insight.evidence) <= 3 for insight in b.insights)
    assert all(
        evidence.id in {posting["id"] for posting in _state()["postings"]}
        for insight in b.insights
        for evidence in insight.evidence
    )
    assert b.run_notes.postings_analysed == 40
    assert out["brief_markdown"].startswith("# Talent Market Brief: Data Analyst, Bangalore")


def test_invented_numbers_are_rejected_then_template_is_used(monkeypatch):
    calls = []

    def liar(facts, titles):
        calls.append(1)
        return BriefDraft(summary="We saw 9999 postings. Pay is great.", job_title=titles[0])

    monkeypatch.setattr(brief_nodes, "run_brief_llm", liar)
    out = brief_nodes.write_brief(_state())
    assert len(calls) == brief_nodes.LLM_ATTEMPTS
    assert "9999" not in out["brief"]["summary"]
    assert any("template" in n for n in out["run_notes"])


def test_llm_crash_uses_template(monkeypatch):
    def boom(facts, titles):
        raise RuntimeError("LLM down")

    monkeypatch.setattr(brief_nodes, "run_brief_llm", boom)
    out = brief_nodes.write_brief(_state())
    assert out["brief"]["summary"]
    assert any("RuntimeError" in n for n in out["run_notes"])


def test_bad_job_title_falls_back_to_most_common(monkeypatch):
    monkeypatch.setattr(
        brief_nodes, "run_brief_llm",
        lambda facts, titles: BriefDraft(summary="Demand is steady. Pay is mixed.", job_title="Wizard"),
    )
    out = brief_nodes.write_brief(_state())
    assert out["brief"]["recommendations"]["job_title"] == "Data Analyst"


def test_no_postings_skips_the_llm(monkeypatch):
    def must_not_run(facts, titles):
        raise AssertionError("LLM should not be called with no postings")

    monkeypatch.setattr(brief_nodes, "run_brief_llm", must_not_run)
    out = brief_nodes.write_brief(_state(n=0, fetch_failed=True))
    b = out["brief"]
    assert b["data_warning"]
    assert b["hiring_outlook"]["label"] == "Competitive"
    assert b["insights"][0]["confidence"] == "Low"
    assert b["recommendations"]["job_title"] == "Data Analyst"
    assert b["recommendations"]["salary_band"]["median"] is None


# ---------- Markdown ----------
def test_markdown_has_every_required_section():
    out = brief_nodes.write_brief(_state(n=5, retries=2))
    md = out["brief_markdown"]
    for heading in ("## Summary", "## Hiring outlook:", "## Insights", "## Recommendations", "## Run notes"):
        assert heading in md
    assert "> **Warning:**" in md
    assert "| Insight | Confidence | Postings behind it |" in md
    assert "Questions asked and answers given" in md
    assert "Which city?" in md


def test_markdown_for_clear_request_says_no_questions():
    state = _state()
    state["qa_history"] = []
    md = brief_nodes.write_brief(state)["brief_markdown"]
    assert "None. The request was clear." in md
    assert "descriptions may be truncated" in md


def test_markdown_escapes_untrusted_evidence_and_rejects_unsafe_link():
    state = _state(n=1)
    state["postings"][0].update({
        "title": "<script>alert(1)</script> `[unsafe](javascript:alert(1))`",
        "company": "<script>alert(1)</script>",
        "url": "javascript:alert(1)",
    })
    # Keep one skill insight so its example posting appears in rendered evidence.
    state["analysis"]["skills"]["top"] = [{
        "skill": "SQL",
        "count": 1,
        "share": 1.0,
        "example_ids": [state["postings"][0]["id"]],
    }]
    out = brief_nodes.write_brief(state)
    md = out["brief_markdown"]
    assert "[unsafe](javascript:alert" not in md
    assert "&lt;script&gt;" in md
    assert r"\`" in md


# ---------- the whole graph ----------
def test_graph_ends_with_a_brief(monkeypatch):
    monkeypatch.setattr(nodes, "run_clarity_llm", lambda s: ClarityCheck(is_clear=True))
    monkeypatch.setattr(
        search_nodes, "search_jobs",
        FakeSearch(lambda a: ok([make_posting(i, title=a["what"]) for i in range(40)])),
    )
    graph = build_graph()
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    graph.invoke({"role": "Data Analyst", "location": "Bangalore"}, cfg)
    snap = graph.get_state(cfg)
    assert snap.next == ()
    b = snap.values["brief"]
    assert b["hiring_outlook"]["label"] in ("Favourable", "Competitive", "Hard to fill")
    assert b["run_notes"]["postings_analysed"] == 40
    assert snap.values["brief_markdown"].startswith("# Talent Market Brief")


def test_graph_survives_api_failure_with_a_warning_brief(monkeypatch):
    monkeypatch.setattr(nodes, "run_clarity_llm", lambda s: ClarityCheck(is_clear=True))
    monkeypatch.setattr(
        search_nodes, "search_jobs",
        FakeSearch(lambda a: {"postings": [], "total_count": 0, "error": "HTTP 500"}),
    )
    graph = build_graph()
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    graph.invoke({"role": "Data Analyst", "location": "Bangalore"}, cfg)
    snap = graph.get_state(cfg)
    assert snap.next == ()
    assert "failed on every call" in snap.values["brief"]["data_warning"]
