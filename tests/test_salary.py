from src.scout.salary import percentile, posting_salary, salary_stats, to_annual


def pay(lo=None, hi=None, currency="USD", predicted=False):
    return {"salary_min": lo, "salary_max": hi, "currency": currency, "salary_is_predicted": predicted}


def test_to_annual_detects_period():
    assert to_annual(85_000, "USD") == (85_000, "annual")
    assert to_annual(45, "USD") == (93_600, "hourly")
    assert to_annual(400, "USD") == (104_000, "daily")
    assert to_annual(5_000, "USD") == (60_000, "monthly")
    assert to_annual(2, "USD") == (None, "dropped")
    assert to_annual(0, "USD") == (None, "dropped")
    assert to_annual(5_000_000, "USD") == (None, "dropped")
    assert to_annual(500, "INR") == (1_040_000, "hourly")
    assert to_annual(80_000, "INR") == (960_000, "monthly")
    assert to_annual(600_000, "INR") == (600_000, "annual")


def test_posting_salary_uses_midpoint():
    assert posting_salary(pay(60_000, 80_000), "USD") == (70_000, "annual")
    assert posting_salary(pay(50_000, None), "USD") == (50_000, "annual")
    assert posting_salary(pay(), "USD") == (None, "none")
    assert posting_salary(pay(60_000, 9_999_999), "USD") == (None, "dropped")
    assert posting_salary(pay(40, 50), "USD") == (93_600, "hourly")
    assert posting_salary(pay(400, 500), "USD") == (117_000, "daily")
    assert posting_salary(pay(60_000, 50), "USD") == (None, "dropped")


def test_percentile():
    data = [1, 2, 3, 4, 5]
    assert percentile(data, 0.5) == 3
    assert percentile(data, 0.25) == 2
    assert percentile(data, 0.75) == 4
    assert percentile([10, 20], 0.5) == 15
    assert percentile([7], 0.9) == 7
    assert percentile([], 0.5) is None


def test_salary_stats_counts_only_real_disclosed_pay():
    postings = [
        pay(60_000, 80_000),
        pay(90_000, 110_000),
        pay(50_000, None),
        pay(70_000, 90_000, predicted=True),  # estimated by Adzuna: not disclosed
        pay(),                                # no pay at all
        pay(40, 50, currency="EUR"),          # other currency: excluded
    ]
    s = salary_stats(postings, "USD")
    assert s["postings_total"] == 6
    assert s["postings_with_pay"] == 3
    assert s["share_with_pay"] == 0.5
    assert s["median"] == 70_000
    assert s["p25"] == 60_000 and s["p75"] == 85_000
    assert s["predicted_excluded"] == 1
    assert s["other_currency_excluded"] == 1
    assert s["outliers_dropped"] == 0


def test_salary_stats_empty():
    s = salary_stats([], "USD")
    assert s["postings_total"] == 0 and s["share_with_pay"] == 0.0
    assert s["median"] is None and s["p25"] is None


def test_salary_stats_converts_hourly():
    s = salary_stats([pay(40, 50)], "USD")
    assert s["median"] == 93_600
    assert s["converted_hourly"] == 1


def test_salary_stats_drops_outliers():
    s = salary_stats([pay(2, 3)], "USD")
    assert s["outliers_dropped"] == 1
    assert s["postings_with_pay"] == 0