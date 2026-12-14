from datetime import datetime, timezone

from src.scout.demand import company_key, demand_stats, parse_date

NOW = datetime(2026, 12, 14, tzinfo=timezone.utc)


def test_parse_date():
    assert parse_date("2026-12-10T08:00:00Z").day == 10
    assert parse_date("2026-12-10").month == 12
    assert parse_date("not a date") is None
    assert parse_date(None) is None


def test_company_key_merges_legal_suffixes():
    assert company_key("ACME Inc.") == company_key("Acme") == "acme"
    assert company_key("Beta Pvt Ltd") == "beta"


def test_demand_stats_recency_and_employers():
    postings = [
        {"created": "2026-12-13T00:00:00Z", "company": "Acme Inc"},   # 1 day old
        {"created": "2026-12-04T00:00:00Z", "company": "ACME Inc."},  # 10 days old
        {"created": "2026-11-04T00:00:00Z", "company": "Acme"},       # 40 days old
        {"created": None, "company": "Beta Ltd"},
        {"created": "garbage", "company": None},
    ]
    out = demand_stats(postings, now=NOW)
    rec, emp = out["recency"], out["employers"]
    assert out["total_postings"] == 5
    assert rec["with_date"] == 3 and rec["without_date"] == 2
    assert rec["median_age_days"] == 10.0
    assert rec["share_last_7_days"] == 0.3333
    assert rec["share_last_14_days"] == 0.6667
    assert emp["top"][0]["postings"] == 3 and emp["top"][0]["share"] == 0.6
    assert emp["distinct"] == 2 and emp["postings_without_employer"] == 1
    assert emp["top_5_share"] == 1.0


def test_demand_stats_empty():
    out = demand_stats([], now=NOW)
    assert out["total_postings"] == 0
    assert out["recency"]["median_age_days"] is None
    assert out["employers"]["top"] == []