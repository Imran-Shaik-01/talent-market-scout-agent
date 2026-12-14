from src.scout.tools.adzuna import search_jobs, _clean
from requests import HTTPError


def test_unsupported_country_returns_error():
    out = search_jobs.invoke({"what": "x", "where": "y", "country": "zz"})
    assert out["postings"] == []
    assert "Unsupported" in out["error"]


def test_clean_handles_missing_fields():
    p = _clean({"id": 1, "title": "Dev"}, "us")
    assert p.id == "1" and p.salary_min is None and p.currency == "USD"


def test_api_error_does_not_expose_credentials(monkeypatch):
    import src.scout.tools.adzuna as adzuna

    app_id, app_key = "private-app-id", "private-app-key"
    monkeypatch.setenv("ADZUNA_APP_ID", app_id)
    monkeypatch.setenv("ADZUNA_APP_KEY", app_key)

    def fail(*args, **kwargs):
        response = type("Response", (), {"status_code": 403})()
        raise HTTPError(f"403 for https://example.test?app_id={app_id}&app_key={app_key}", response=response)

    monkeypatch.setattr(adzuna.requests, "get", fail)
    result = adzuna.search_jobs.invoke({"what": "engineer", "where": "Austin"})

    assert result["error"] == "API error: HTTPError (HTTP 403)"
    assert app_id not in result["error"]
    assert app_key not in result["error"]