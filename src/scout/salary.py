"""Salary cleaning: one currency, one period (annual), median and middle 50%."""
HOURS_PER_YEAR = 2080
DAYS_PER_YEAR = 260
MONTHS_PER_YEAR = 12

# Believable ANNUAL pay range per currency: (low, high).
ANNUAL_RANGE = {
    "USD": (10_000, 1_000_000),
    "INR": (100_000, 20_000_000),
    "GBP": (8_000, 600_000),
    "AUD": (15_000, 800_000),
    "CAD": (10_000, 800_000),
    "SGD": (10_000, 800_000),
    "EUR": (8_000, 700_000),
    "NZD": (15_000, 800_000),
}
DEFAULT_RANGE = (5_000, 2_000_000)


def percentile(sorted_values: list[float], q: float) -> float | None:
    """Percentile with linear interpolation. q is between 0 and 1."""
    n = len(sorted_values)
    if n == 0:
        return None
    if n == 1:
        return sorted_values[0]
    pos = (n - 1) * q
    lower = int(pos)
    upper = min(lower + 1, n - 1)
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (pos - lower)


def to_annual(value: float | None, currency: str) -> tuple[float | None, str]:
    """Turn one pay number into an annual number.
    Returns (annual value, how). 'how' is annual, hourly, monthly or dropped."""
    low, high = ANNUAL_RANGE.get(currency, DEFAULT_RANGE)
    if value is None or value <= 0:
        return None, "dropped"
    if low <= value <= high:
        return value, "annual"
    if value < low:  # too small to be a yearly salary: maybe hourly, daily or monthly
        hourly = value * HOURS_PER_YEAR
        daily = value * DAYS_PER_YEAR
        monthly = value * MONTHS_PER_YEAR
        # Heuristic: small values that fit an hourly annual amount are hourly.
        # Mid-size values that fit a daily annual amount are daily.
        if low <= hourly <= high and value <= low / 100:
            return hourly, "hourly"
        if low <= daily <= high and value <= low / 20:
            return daily, "daily"
        if low <= hourly <= high:
            return hourly, "hourly"
        if low <= monthly <= high:
            return monthly, "monthly"
    return None, "dropped"


def _pay_values(posting: dict) -> list[float]:
    values = []
    for key in ("salary_min", "salary_max"):
        v = posting.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            values.append(float(v))
    return values


def posting_salary(posting: dict, currency: str) -> tuple[float | None, str]:
    """One annual figure for a posting (the midpoint of min and max).
    how = 'none' (no pay stated), 'dropped' (looks wrong), or annual / hourly / monthly."""
    values = _pay_values(posting)
    if not values:
        return None, "none"
    converted, methods = [], []
    for v in values:
        annual, method = to_annual(v, currency)
        if annual is None:
            return None, "dropped"
        converted.append(annual)
        methods.append(method)
    distinct_methods = set(methods)
    if len(distinct_methods) > 1:
        return None, "dropped"
    how = methods[0] if methods else "annual"
    return sum(converted) / len(converted), how


def _round(x: float | None) -> int | None:
    return None if x is None else round(x)


def salary_stats(postings: list[dict], currency: str) -> dict:
    """Median, middle 50%, and how many postings really disclose pay.
    Estimated (predicted) salaries are NOT disclosed pay, so they are left out."""
    total = len(postings)
    values: list[int] = []
    predicted = dropped = other_currency = hourly = daily = monthly = 0

    for p in postings:
        if not _pay_values(p):
            continue  # no pay stated
        if p.get("salary_is_predicted"):
            predicted += 1
            continue
        if (p.get("currency") or currency) != currency:
            other_currency += 1
            continue
        value, how = posting_salary(p, currency)
        if value is None:
            dropped += 1
            continue
        values.append(round(value))
        if how == "hourly":
            hourly += 1
        elif how == "daily":
            daily += 1
        elif how == "monthly":
            monthly += 1

    values.sort()
    n = len(values)
    return {
        "currency": currency,
        "period": "annual",
        "postings_total": total,
        "postings_with_pay": n,
        "share_with_pay": round(n / total, 4) if total else 0.0,
        "median": _round(percentile(values, 0.5)),
        "p25": _round(percentile(values, 0.25)),
        "p75": _round(percentile(values, 0.75)),
        "min": values[0] if n else None,
        "max": values[-1] if n else None,
        "predicted_excluded": predicted,
        "outliers_dropped": dropped,
        "other_currency_excluded": other_currency,
        "converted_hourly": hourly,
        "converted_daily": daily,
        "converted_monthly": monthly,
    }