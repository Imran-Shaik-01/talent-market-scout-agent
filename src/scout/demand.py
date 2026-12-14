"""Demand numbers: how many postings, how recent, who is hiring."""
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone

from src.scout.salary import percentile

COMPANY_SUFFIXES = {
    "inc", "llc", "ltd", "limited", "pvt", "private", "corp", "corporation",
    "co", "plc", "gmbh", "lp", "llp", "sa", "ag",
}


def company_key(name: str | None) -> str:
    """Same key for 'Acme Inc.', 'ACME' and 'Acme'."""
    words = re.sub(r"[^a-z0-9 ]+", " ", (name or "").lower()).split()
    while len(words) > 1 and words[-1] in COMPANY_SUFFIXES:
        words.pop()
    return " ".join(words)


def parse_date(value) -> datetime | None:
    """Read an ISO date like 2026-12-10T08:00:00Z. Returns None if it can't."""
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = datetime.strptime(text[:10], "%Y-%m-%d")
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def demand_stats(postings: list[dict], now: datetime | None = None, top_n: int = 10) -> dict:
    now = now or datetime.now(timezone.utc)
    total = len(postings)

    # ----- recency -----
    ages: list[float] = []
    for p in postings:
        created = parse_date(p.get("created"))
        if created is not None:
            ages.append(max(0.0, (now - created).total_seconds() / 86400))
    ages.sort()
    known = len(ages)

    def share_within(days: int) -> float | None:
        return round(sum(1 for a in ages if a <= days) / known, 4) if known else None

    recency = {
        "with_date": known,
        "without_date": total - known,
        "median_age_days": round(percentile(ages, 0.5), 1) if known else None,
        "newest_age_days": round(ages[0], 1) if known else None,
        "oldest_age_days": round(ages[-1], 1) if known else None,
        "share_last_7_days": share_within(7),
        "share_last_14_days": share_within(14),
        "share_last_30_days": share_within(30),
    }

    # ----- employers -----
    counts: Counter = Counter()
    forms: dict[str, Counter] = defaultdict(Counter)
    missing = 0
    for p in postings:
        name = (p.get("company") or "").strip()
        key = company_key(name)
        if not key:
            missing += 1
            continue
        counts[key] += 1
        forms[key][name] += 1

    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    with_employer = sum(counts.values())
    employers = {
        "distinct": len(counts),
        "postings_without_employer": missing,
        "top_5_share": round(sum(n for _, n in ranked[:5]) / with_employer, 4) if with_employer else None,
        "top": [
            {
                "employer": forms[key].most_common(1)[0][0],
                "postings": n,
                "share": round(n / total, 4),
            }
            for key, n in ranked[:top_n]
        ],
    }
    return {"total_postings": total, "recency": recency, "employers": employers}