from src.scout.tools.adzuna import search_jobs, _clean


def test_unsupported_country_returns_error():
    out = search_jobs.invoke({"what": "x", "where": "y", "country": "zz"})
    assert out["postings"] == []
    assert "Unsupported" in out["error"]


def test_clean_handles_missing_fields():
    p = _clean({"id": 1, "title": "Dev"}, "us")
    assert p.id == "1" and p.salary_min is None and p.currency == "USD"