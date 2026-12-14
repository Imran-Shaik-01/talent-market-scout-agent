from src.scout import search_nodes
from src.scout.planning import (
    apply_plan_edits,
    broaden_plan,
    dedupe_postings,
    filter_relevant,
    guess_country,
    qty,
    sanitize_plan,
)
from src.scout.state import SearchPlan
from tests.helpers import make_posting


def test_qty_uses_singular_only_for_one():
    assert qty(1, "posting") == "1 posting"
    assert qty(0, "posting") == "0 postings"
    assert qty(42, "relevant posting") == "42 relevant postings"
    assert qty(1, "salary", "salaries") == "1 salary"


def test_dedupe_by_id_and_by_title_company_location():
    a = make_posting(1, company="Acme")
    same_id = make_posting(1, company="Other")
    same_job = make_posting(2, company="ACME")  # new id, same title/company/location
    different = make_posting(3, company="Beta")
    out = dedupe_postings([a, same_id, same_job, different])
    assert [p["id"] for p in out] == ["1", "3"]


def test_dedupe_keeps_postings_without_company():
    a = make_posting(1)
    b = make_posting(2)
    a["company"] = None
    b["company"] = None
    assert len(dedupe_postings([a, b])) == 2


def test_relevance_filter():
    postings = [
        make_posting(1, title="Senior Data Analyst"),
        make_posting(2, title="Data Analysts - Marketing"),
        make_posting(3, title="Software Engineer"),
    ]
    out = filter_relevant(postings, ["Data Analyst"])
    assert [p["id"] for p in out] == ["1", "2"]


def test_guess_country():
    assert guess_country("Bangalore") == "in"
    assert guess_country("Dallas, Texas") == "us"
    assert guess_country("London") == "gb"


def test_sanitize_plan():
    plan = SearchPlan(
        title_variants=["data analyst", "Data Analyst", "BI Analyst"],
        location=" Pune ",
        country="zz",
        max_days_old=9999,
        target_postings=1,
    )
    clean, notes = sanitize_plan(plan, role="Data Analyst")
    assert clean.title_variants == ["Data Analyst", "BI Analyst"]
    assert clean.location == "Pune"
    assert clean.country == "us" and notes
    assert clean.max_days_old == 365 and clean.target_postings == 10


def test_broaden_plan_steps():
    plan = SearchPlan(title_variants=["Senior Data Analyst"], location="Dallas, Texas", max_days_old=30)
    p1, note1 = broaden_plan(plan, 1)
    assert p1.max_days_old == 60 and "Data Analyst" in p1.title_variants and "Retry 1" in note1
    p2, note2 = broaden_plan(p1, 2)
    assert p2.max_days_old == 90 and p2.location == "Texas" and "Retry 2" in note2
    p3, _ = broaden_plan(SearchPlan(title_variants=["x"], location="Bangalore", country="in"), 2)
    assert p3.location == ""


def test_apply_plan_edits():
    plan = SearchPlan(title_variants=["Data Analyst"], location="Pune", country="in")
    same, note = apply_plan_edits(plan, "approve")
    assert same == plan and "approved" in note
    edited, note = apply_plan_edits(plan, {"location": "Mumbai", "max_days_old": "14", "titles": "x"})
    assert edited.location == "Mumbai" and edited.max_days_old == 14 and "edited" in note
    junk, note = apply_plan_edits(plan, 12345)
    assert junk == plan and "not understood" in note


def test_safe_calls_cleans_model_output():
    plan = SearchPlan(title_variants=["Data Analyst"], location="Pune", country="in", max_days_old=45)
    raw = [
        {"what": "Data Analyst", "page": 99, "where": "Mars", "country": "gb"},
        {"what": "data analyst", "page": 5},  # repeat of page 5
        {"what": "", "page": 1},              # empty title
        {"what": "BI Analyst", "page": "x"},  # bad page
    ]
    calls = search_nodes.safe_calls(raw, plan)
    assert [(c["what"], c["page"]) for c in calls] == [("Data Analyst", 5), ("BI Analyst", 1)]
    assert all(c["where"] == "Pune" and c["country"] == "in" and c["max_days_old"] == 45 for c in calls)


def test_route_after_fetch():
    enough = {"postings": [{}] * 15, "retry_count": 0}
    few = {"postings": [{}] * 3, "retry_count": 0}
    assert search_nodes.route_after_fetch(enough) == "analyse"
    assert search_nodes.route_after_fetch(few) == "broaden"
    assert search_nodes.route_after_fetch({**few, "retry_count": 2}) == "analyse"
    assert search_nodes.route_after_fetch({**few, "fetch_failed": True}) == "analyse"

def test_broaden_always_widens_dates():
    plan = SearchPlan(title_variants=["x"], location="A, B", max_days_old=60)
    p1, _ = broaden_plan(plan, 1)
    assert p1.max_days_old == 120
    p2, _ = broaden_plan(p1, 2)
    assert p2.max_days_old == 180
    capped, _ = broaden_plan(SearchPlan(title_variants=["x"], max_days_old=300), 1)
    assert capped.max_days_old == 365