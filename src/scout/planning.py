"""Pure helper functions: plan cleaning, dedupe, relevance, broadening."""
import re
from typing import Any

from src.scout.state import SearchPlan
from src.scout.tools.adzuna import SUPPORTED_COUNTRIES

MAX_VARIANTS = 5
MIN_POSTINGS = 15   # fewer relevant postings than this = "too few", so we broaden
MAX_RETRIES = 2


def qty(n: int, singular: str, plural: str | None = None) -> str:
    """Count plus the right word: '1 posting' or '2 postings'."""
    word = singular if n == 1 else (plural if plural is not None else (f"{singular}es" if singular.endswith(("ch", "sh", "s", "x")) else f"{singular}s"))
    return f"{n} {word}"


SENIORITY_WORDS = {
    "senior", "junior", "sr", "jr", "lead", "principal", "staff", "entry", "level", "intern",
}
STOP_WORDS = {"and", "or", "of", "the", "a", "an", "in", "at", "for", "to", "with"}
APPROVE_WORDS = {"", "y", "yes", "ok", "okay", "approve", "approved", "go", "proceed", "true"}

COUNTRY_HINTS = {
    "in": ["india", "bangalore", "bengaluru", "hyderabad", "mumbai", "delhi", "pune",
           "chennai", "kolkata", "noida", "gurgaon", "gurugram", "ahmedabad",
           "mysore", "mysuru", "karnataka", "kerala", "kochi", "cochin", "coimbatore",
           "jaipur", "lucknow", "chandigarh", "indore", "bhopal", "nagpur", "surat",
           "vadodara", "patna", "bhubaneswar", "nashik", "thane", "navi mumbai",
           "visakhapatnam", "vizag", "mangalore", "mangaluru", "trivandrum",
           "thiruvananthapuram", "telangana", "tamil nadu", "maharashtra", "gujarat",
           "andhra pradesh", "goa"],
    "gb": ["uk", "united kingdom", "england", "scotland", "wales", "london",
           "manchester", "birmingham", "leeds", "glasgow"],
    "ca": ["canada", "toronto", "vancouver", "montreal", "ottawa", "calgary", "ontario", "quebec"],
    "au": ["australia", "sydney", "melbourne", "brisbane", "perth", "adelaide"],
    "sg": ["singapore"],
    "de": ["germany", "berlin", "munich", "hamburg", "frankfurt"],
    "fr": ["france", "paris", "lyon"],
    "nl": ["netherlands", "amsterdam", "rotterdam"],
    "nz": ["new zealand", "auckland", "wellington"],
}


def guess_country(location: str) -> str:
    """Guess the Adzuna country code from a location. Defaults to 'us'."""
    text = (location or "").lower()
    for code, words in COUNTRY_HINTS.items():
        for word in words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                return code
    return "us"


# ---------- text helpers ----------
def _stem(token: str) -> str:
    return token[:-1] if len(token) > 3 and token.endswith("s") else token


def _tokens(text: str | None) -> list[str]:
    words = re.findall(r"[a-z0-9+#]+", (text or "").lower())
    return [_stem(w) for w in words if w not in STOP_WORDS]


def _norm(text: str | None) -> str:
    return " ".join(_tokens(text))


# ---------- dedupe and relevance ----------
def dedupe_postings(postings: list[dict]) -> list[dict]:
    """Remove repeats: same id, or same title + company + location."""
    seen_ids: set[str] = set()
    seen_keys: set[tuple] = set()
    unique: list[dict] = []
    for p in postings:
        pid = str(p.get("id") or "")
        if pid in ("", "None"):
            pid = ""
        key = None
        if p.get("company"):  # without a company, titles alone would merge different jobs
            key = (_norm(p.get("title")), _norm(p.get("company")), _norm(p.get("location")))
        if (pid and pid in seen_ids) or (key and key in seen_keys):
            continue
        if pid:
            seen_ids.add(pid)
        if key:
            seen_keys.add(key)
        unique.append(p)
    return unique


def is_relevant(title: str, variants: list[str]) -> bool:
    """A posting is relevant if its title has every word of at least one title variant."""
    title_tokens = set(_tokens(title))
    for variant in variants:
        needed = _tokens(variant)
        if needed and all(t in title_tokens for t in needed):
            return True
    return False


def filter_relevant(postings: list[dict], variants: list[str]) -> list[dict]:
    return [p for p in postings if is_relevant(p.get("title", ""), variants)]


# ---------- plan cleaning ----------
def sanitize_plan(plan: SearchPlan, role: str = "") -> tuple[SearchPlan, list[str]]:
    """Clean an LLM or user plan so the rest of the graph can trust it."""
    notes: list[str] = []

    candidates = ([role] if role else []) + list(plan.title_variants)
    variants: list[str] = []
    seen: set[str] = set()
    for v in candidates:
        clean = " ".join(str(v).split())
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            variants.append(clean)

    country = (plan.country or "").strip().lower()
    if country not in SUPPORTED_COUNTRIES:
        notes.append(f"Country '{plan.country}' is not supported by Adzuna; using 'us'.")
        country = "us"

    clean_plan = SearchPlan(
        title_variants=variants[:MAX_VARIANTS],
        location=(plan.location or "").strip(),
        country=country,
        max_days_old=max(1, min(int(plan.max_days_old), 365)),
        target_postings=max(10, min(int(plan.target_postings), 300)),
    )
    return clean_plan, notes


def apply_plan_edits(plan: SearchPlan, reply: Any) -> tuple[SearchPlan, str]:
    """Apply the user's reply to the plan pause. Never raises."""
    if reply is None or reply is True or (
        isinstance(reply, str) and reply.strip().lower() in APPROVE_WORDS
    ):
        return plan, "Search plan approved by the user without changes."
    if not isinstance(reply, dict):
        return plan, "Plan reply was not understood; kept the proposed plan."

    data = plan.model_dump()
    changed: list[str] = []
    for key in ("title_variants", "location", "country", "max_days_old", "target_postings"):
        value = reply.get(key)
        if value in (None, ""):
            continue
        if key == "title_variants":
            if isinstance(value, str):
                value = value.split(",")
            value = [str(v).strip() for v in value if str(v).strip()]
            if not value:
                continue
        elif key in ("max_days_old", "target_postings"):
            try:
                value = int(value)
            except (TypeError, ValueError):
                continue
        else:
            value = str(value).strip()
        data[key] = value
        changed.append(key)

    if not changed:
        return plan, "Search plan approved by the user without changes."
    new_plan, _ = sanitize_plan(SearchPlan(**data))
    if not new_plan.title_variants:
        new_plan = new_plan.model_copy(update={"title_variants": plan.title_variants})

    # A location edit is stronger evidence than an unsupported or stale country
    # returned by the UI. Keep every fetch inside the country implied by the city.
    hint = guess_country(new_plan.location)
    if hint != "us" and new_plan.country != hint:
        new_plan = new_plan.model_copy(update={"country": hint})
        changed.append("country")
    return new_plan, f"User edited the search plan ({', '.join(changed)})."


# ---------- broadening ----------
def broaden_plan(plan: SearchPlan, retry_number: int) -> tuple[SearchPlan, str]:
    """Make the search wider. Retry 1: dates and titles. Retry 2: dates and location.
    Every retry widens the date range, so a retry is never a repeat of the last search."""
    if retry_number <= 1:
        days = min(365, max(60, plan.max_days_old * 2))
        variants = list(plan.title_variants)
        seen = {v.lower() for v in variants}
        for v in plan.title_variants:
            short = " ".join(w for w in v.split() if w.lower() not in SENIORITY_WORDS)
            if short and short.lower() not in seen:
                seen.add(short.lower())
                variants.append(short)
        new = plan.model_copy(update={
            "title_variants": variants[:MAX_VARIANTS],
            "max_days_old": days,
        })
        extra = " and added looser job titles" if len(new.title_variants) > len(plan.title_variants) else ""
        return new, f"Retry 1: widened the date range from {plan.max_days_old} to {days} days{extra}."

    days = min(365, max(90, int(plan.max_days_old * 1.5)))
    wider = plan.location.rsplit(",", 1)[1].strip() if "," in plan.location else ""
    new = plan.model_copy(update={"location": wider, "max_days_old": days})
    if not plan.location.strip():
        place = "the location was already the whole country"
    else:
        where = f"'{wider}'" if wider else f"the whole country ({plan.country})"
        place = f"the location was widened from '{plan.location}' to {where}"
    return new, f"Retry 2: widened the date range to {days} days; {place}."