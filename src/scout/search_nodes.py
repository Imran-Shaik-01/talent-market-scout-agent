"""Phase 3 nodes: plan the search, fetch postings, broaden when there are too few."""
import math
from typing import Literal

from langgraph.types import interrupt

from src.scout.llm import get_llm
from src.scout.planning import (
    MAX_RETRIES,
    MIN_POSTINGS,
    apply_plan_edits,
    broaden_plan,
    dedupe_postings,
    filter_relevant,
    guess_country,
    sanitize_plan,
)
from src.scout.state import AgentState, SearchPlan
from src.scout.tools.adzuna import CURRENCY_BY_COUNTRY, SUPPORTED_COUNTRIES, search_jobs

MAX_TOOL_CALLS = 8
MAX_PAGE = 5


# ---------- Node: plan_search ----------
def _plan_prompt(state: AgentState) -> str:
    return f"""You plan a job-board search for a hiring request.

Role: {state.get("role")}
Location: {state.get("location")}
Seniority: {state.get("seniority") or "not given"}
Work mode: {state.get("work_mode") or "not given"}

Return a search plan:
- title_variants: 2 to 4 job titles employers really use for this role (synonyms).
  Most common title first. Do NOT add seniority words like Senior or Junior.
- location: the city, state or region to search.
- country: 2-letter Adzuna code. Choose from: {", ".join(sorted(SUPPORTED_COUNTRIES))}.
- max_days_old: 30 (use 60 if the role is very niche).
- target_postings: 100.
"""


def run_plan_llm(state: AgentState) -> SearchPlan:
    """Ask Gemini for a structured SearchPlan."""
    llm = get_llm().with_structured_output(SearchPlan)
    result = llm.invoke(_plan_prompt(state))
    if result is None:
        raise ValueError("LLM returned no structured output")
    return result


def plan_search(state: AgentState) -> dict:
    role = state.get("role", "")
    location = state.get("location", "")
    notes: list[str] = []

    try:
        plan = run_plan_llm(state)
    except Exception as e:
        plan = SearchPlan(title_variants=[role], location=location, country=guess_country(location))
        notes.append(f"Search-plan LLM failed ({type(e).__name__}); used a simple default plan.")

    if not plan.location.strip():
        plan = plan.model_copy(update={"location": location})

    # Safety check: a known city or country name beats a wrong LLM guess.
    hint = guess_country(location)
    if hint != "us" and plan.country.lower() != hint:
        notes.append(f"Country corrected from '{plan.country}' to '{hint}' based on the location.")
        plan = plan.model_copy(update={"country": hint})

    plan, plan_notes = sanitize_plan(plan, role)
    notes += plan_notes

    update: dict = {"search_plan": plan.model_dump()}
    if not state.get("currency"):
        currency = CURRENCY_BY_COUNTRY.get(plan.country)
        if currency:
            update["currency"] = currency
            notes.append(f"Currency set to {currency} from the country.")
    if state.get("seniority"):
        notes.append(
            f"Seniority '{state['seniority']}' is not used as a search filter "
            "(it is kept for the recommendations)."
        )
    notes.append(
        f"Search plan: titles={plan.title_variants}, location='{plan.location}', "
        f"country={plan.country}, last {plan.max_days_old} days, target {plan.target_postings}."
    )
    update["run_notes"] = notes
    return update


def route_after_plan(state: AgentState) -> Literal["review_plan", "fetch_postings"]:
    return "review_plan" if state.get("require_plan_approval") else "fetch_postings"


# ---------- Node: review_plan (optional second pause) ----------
def review_plan(state: AgentState) -> dict:
    """Pause so the user can approve or edit the plan. Resumes with Command(resume=...)."""
    plan = SearchPlan(**state["search_plan"])
    reply = interrupt({"type": "approve_plan", "plan": plan.model_dump()})
    new_plan, note = apply_plan_edits(plan, reply)
    return {"search_plan": new_plan.model_dump(), "run_notes": [note]}


# ---------- Node: fetch_postings (the model decides the tool calls) ----------
def _fetch_prompt(plan: SearchPlan, attempt: int) -> str:
    return f"""You collect job postings with the search_jobs tool.

Search plan:
- Title variants: {plan.title_variants}
- Target postings in total: {plan.target_postings}
- Attempt: {attempt + 1}

Call search_jobs once for each title variant (put the variant in 'what').
Each page holds up to 50 postings. Ask for more pages (up to {MAX_PAGE}) when you need
more postings to reach the target. Use results_per_page=50.
You may make several tool calls in one reply. Location, country and date range
are set for you, so any value you give for those is ignored.
"""


def request_tool_calls(plan: SearchPlan, attempt: int) -> list[dict]:
    """Let Gemini decide which search_jobs calls to make (tool calling)."""
    llm = get_llm().bind_tools([search_jobs])
    message = llm.invoke(_fetch_prompt(plan, attempt))
    return [dict(tc["args"]) for tc in (message.tool_calls or []) if tc.get("name") == "search_jobs"]


def default_calls(plan: SearchPlan) -> list[dict]:
    """Backup calls if the model makes none: every variant, enough pages for the target."""
    variants = plan.title_variants or [""]
    pages = min(MAX_PAGE, max(1, math.ceil(plan.target_postings / (50 * len(variants)))))
    return [{"what": v, "page": p} for v in variants for p in range(1, pages + 1)]


def safe_calls(raw_calls: list[dict], plan: SearchPlan) -> list[dict]:
    """Clean the model's calls: fix pages, drop repeats, cap the number,
    and force location, country and dates from the plan."""
    calls: list[dict] = []
    seen: set[tuple] = set()
    for args in raw_calls:
        what = str(args.get("what") or "").strip()
        if not what:
            continue
        try:
            page = int(args.get("page") or 1)
        except (TypeError, ValueError):
            page = 1
        page = min(max(page, 1), MAX_PAGE)
        key = (what.lower(), page)
        if key in seen:
            continue
        seen.add(key)
        calls.append({
            "what": what,
            "where": plan.location,
            "country": plan.country,
            "max_days_old": plan.max_days_old,
            "page": page,
            "results_per_page": 50,
        })
        if len(calls) >= MAX_TOOL_CALLS:
            break
    return calls


def fetch_postings(state: AgentState) -> dict:
    plan = SearchPlan(**state["search_plan"])
    attempt = state.get("retry_count", 0)
    notes: list[str] = []
    errors: list[str] = []

    try:
        raw_calls = request_tool_calls(plan, attempt)
    except Exception as e:
        raw_calls = []
        notes.append(f"Model tool-calling failed ({type(e).__name__}); used default searches.")

    calls = safe_calls(raw_calls, plan)
    if not calls:
        calls = safe_calls(default_calls(plan), plan)
        if not notes:
            notes.append("Model made no valid search calls; used default searches.")

    new_postings: list[dict] = []
    totals: dict = {}
    ok_calls = 0
    for args in calls:
        result = search_jobs.invoke(args)
        if result.get("error"):
            errors.append(f"{args['what']} (page {args['page']}): {result['error']}")
            continue
        ok_calls += 1
        new_postings.extend(result.get("postings", []))
        totals[args["what"]] = max(totals.get(args["what"], 0), result.get("total_count", 0))

    combined = list(state.get("postings") or []) + new_postings
    unique = dedupe_postings(combined)
    relevant = filter_relevant(unique, plan.title_variants)
    notes.append(
        f"Search {attempt + 1}: {ok_calls}/{len(calls)} API calls worked, "
        f"{len(new_postings)} postings fetched; {len(combined) - len(unique)} duplicates removed, "
        f"{len(unique) - len(relevant)} off-topic dropped; {len(relevant)} relevant postings in total."
    )
    if errors:
        notes.append(f"{len(errors)} API call(s) failed; see fetch errors.")

    return {
        "postings": relevant,
        "fetch_errors": errors,
        "fetch_failed": bool(calls) and ok_calls == 0,
        "variant_totals": totals if ok_calls else state.get("variant_totals", {}),
        "run_notes": notes,
    }


# ---------- Routing decision 2: enough postings, or fetch again ----------
def route_after_fetch(state: AgentState) -> Literal["broaden", "analyse"]:
    if state.get("fetch_failed"):
        return "analyse"  # API is down or the key is wrong; broadening cannot help
    if len(state.get("postings", [])) >= MIN_POSTINGS:
        return "analyse"
    if state.get("retry_count", 0) < MAX_RETRIES:
        return "broaden"
    return "analyse"  # retries used up: continue with what we have


# ---------- Node: broaden ----------
def broaden(state: AgentState) -> dict:
    retry = state.get("retry_count", 0) + 1
    plan = SearchPlan(**state["search_plan"])
    new_plan, note = broaden_plan(plan, retry)
    return {"search_plan": new_plan.model_dump(), "retry_count": retry, "run_notes": [note]}


# ---------- Placeholder for Phase 4 ----------
def analyse(state: AgentState) -> dict:
    count = len(state.get("postings", []))
    retries = state.get("retry_count", 0)
    notes: list[str] = []
    if state.get("fetch_failed"):
        notes.append("The job search failed on every call, so there are no postings. The brief must say this.")
    elif count == 0:
        notes.append(f"No relevant postings found after {retries} broadening retries.")
    elif count < MIN_POSTINGS:
        notes.append(
            f"Only {count} relevant postings found after {retries} broadening retries "
            f"(wanted {MIN_POSTINGS}); continuing with what we have. Confidence will be low."
        )
    else:
        notes.append(f"{count} relevant postings ready for analysis.")
    notes.append("Analysis will be added in Phase 4.")
    return {"run_notes": notes}