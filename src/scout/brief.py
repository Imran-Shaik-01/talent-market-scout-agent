"""Phase 5 helpers (no LLM, no network): every number in the brief is made here from the analysis.

The LLM only writes the summary sentences and picks a job title from a list.
"""
import re
from collections import Counter
from html import escape
from urllib.parse import quote, urlsplit

from src.scout.planning import MIN_POSTINGS, qty
from src.scout.demand import company_key
from src.scout.state import (
    HiringOutlook,
    Insight,
    MarketBrief,
    PostingEvidence,
    Recommendations,
    SalaryBand,
    SkillRecommendation,
)

# ---------- Confidence thresholds (explained in the Markdown legend and the write-up) ----------
HIGH_MIN = 30           # 30+ postings behind a finding = strong evidence
MEDIUM_MIN = 10         # 10 to 29 postings = partial evidence; below 10 = thin
PAY_SPREAD_LIMIT = 0.5  # if the middle 50% of pay is wider than half the median, pay is "mixed"
LEVELS = ["Low", "Medium", "High"]

# ---------- Hiring outlook thresholds (a demand-side estimate) ----------
BIG_VOLUME = 50         # primary-title market listings
MEDIUM_VOLUME = 25
FRESH_SHARE = 0.6       # share of postings from the last 14 days that counts as "hiring now"
MANY_EMPLOYERS = 25

MAX_INSIGHT_SKILLS = 3
MAX_RECOMMENDED_SKILLS = 8
SKILL_TRUNCATION_WARNING = (
    "Skill findings are directional: Adzuna descriptions may be truncated, "
    "so some requested skills can be missing."
)


# ---------- small formatting helpers ----------
def pct(x) -> str:
    return "n/a" if x is None else f"{x:.0%}"


def money(x, currency: str) -> str:
    return "n/a" if x is None else f"{currency} {x:,.0f}"


def confidence_for(evidence_count: int, mixed: bool = False) -> str:
    """High / Medium / Low from the number of postings. 'Mixed' evidence drops one level."""
    if evidence_count >= HIGH_MIN:
        level = 2
    elif evidence_count >= MEDIUM_MIN:
        level = 1
    else:
        level = 0
    if mixed:
        level = max(0, level - 1)
    return LEVELS[level]


def pay_is_mixed(pay: dict) -> bool:
    """True when pay is spread out, so one 'typical' number is less trustworthy."""
    median, p25, p75 = pay.get("median"), pay.get("p25"), pay.get("p75")
    if not median or p25 is None or p75 is None:
        return False
    return (p75 - p25) / median > PAY_SPREAD_LIMIT


# ---------- Insights ----------
def _evidence(
    postings: list[dict],
    ids: set[str] | None = None,
    predicate=None,
    limit: int = 3,
) -> list[PostingEvidence]:
    selected = []
    for posting in postings:
        posting_id = str(posting.get("id") or "")
        if ids is not None and posting_id not in ids:
            continue
        if predicate is not None and not predicate(posting):
            continue
        selected.append(PostingEvidence(
            id=posting_id,
            title=str(posting.get("title") or ""),
            company=posting.get("company"),
            url=posting.get("url"),
        ))
        if len(selected) == limit:
            break
    return selected


def build_insights(analysis: dict, postings: list[dict] | None = None) -> list[Insight]:
    postings = postings or []
    total = analysis["postings_analysed"]
    if total == 0:
        return [Insight(
            text="No relevant postings were found, so there are no market findings to show.",
            confidence="Low",
            evidence_count=0,
            evidence=[],
        )]

    demand, pay, skills = analysis["demand"], analysis["compensation"], analysis["skills"]["top"]
    recency, employers = demand["recency"], demand["employers"]
    days = (analysis.get("search", {}).get("final_plan") or {}).get("max_days_old")
    insights: list[Insight] = []

    # 1. Volume
    text = f"{qty(total, 'relevant posting')} analysed"
    text += f" (posted in the last {days} days)." if days else "."
    insights.append(Insight(
        text=text,
        confidence=confidence_for(total),
        evidence_count=total,
        evidence=_evidence(postings),
    ))

    # 2. Recency
    if recency["with_date"]:
        insights.append(Insight(
            text=(
                f"Median posting age is {recency['median_age_days']} days; "
                f"{pct(recency['share_last_14_days'])} were posted in the last 14 days."
            ),
            confidence=confidence_for(recency["with_date"]),
            evidence_count=recency["with_date"],
            evidence=_evidence(postings, predicate=lambda p: bool(p.get("created"))),
        ))

    # 3. Employers
    with_employer = total - employers["postings_without_employer"]
    if employers["top"]:
        top = ", ".join(f"{e['employer']} ({e['postings']})" for e in employers["top"][:3])
        top_company_keys = {
            company_key(e["employer"]) for e in employers["top"][:3]
        }
        insights.append(Insight(
            text=(
                f"{qty(employers['distinct'], 'employer')} are hiring. Top: {top}. "
                f"The top 5 employers hold {pct(employers['top_5_share'])} of postings that name an employer."
            ),
            confidence=confidence_for(with_employer),
            evidence_count=with_employer,
            evidence=_evidence(
                postings,
                predicate=lambda p: company_key(p.get("company")) in top_company_keys,
            ),
        ))

    # 4. Pay disclosure
    insights.append(Insight(
        text=(
            f"{pay['postings_with_pay']} of {total} postings ({pct(pay['share_with_pay'])}) "
            "disclose pay."
        ),
        confidence=confidence_for(total),
        evidence_count=total,
        evidence=_evidence(
            postings,
            predicate=lambda p: bool(p.get("salary_min") or p.get("salary_max"))
            and not p.get("salary_is_predicted"),
        ),
    ))

    # 5. Pay level
    if pay["postings_with_pay"]:
        cur = pay["currency"]
        insights.append(Insight(
            text=(
                f"Median pay is {money(pay['median'], cur)} per year; the middle 50% earn "
                f"{money(pay['p25'], cur)} to {money(pay['p75'], cur)}."
            ),
            confidence=confidence_for(pay["postings_with_pay"], mixed=pay_is_mixed(pay)),
            evidence_count=pay["postings_with_pay"],
            evidence=_evidence(
                postings,
                predicate=lambda p: bool(p.get("salary_min") or p.get("salary_max"))
                and not p.get("salary_is_predicted"),
            ),
        ))

    # 6. Skills (each counted once per posting)
    for s in skills[:MAX_INSIGHT_SKILLS]:
        insights.append(Insight(
            text=(
                f"{s['skill']} is requested in {s['count']} of {total} postings "
                f"({pct(s['share'])}). {SKILL_TRUNCATION_WARNING}"
            ),
            confidence="Low",
            evidence_count=s["count"],
            evidence=_evidence(postings, ids=set(s.get("example_ids", []))),
        ))
    return insights


# ---------- Job title candidates ----------
def _title_key(title: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9+# ]+", " ", (title or "").lower()).split())


def title_candidates(postings: list[dict], limit: int = 5) -> list[tuple[str, int]]:
    """The most common real titles in the postings: [(title, number of postings), ...]."""
    counts: Counter = Counter()
    forms: dict[str, Counter] = {}
    for p in postings:
        raw = " ".join((p.get("title") or "").split())
        key = _title_key(raw)
        if not key:
            continue
        counts[key] += 1
        forms.setdefault(key, Counter())[raw] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return [(forms[key].most_common(1)[0][0], n) for key, n in ranked]


def pick_title(choice: str | None, candidates: list[tuple[str, int]], role: str) -> tuple[str, str]:
    """Use the LLM's choice only if it is really one of the candidates."""
    if not candidates:
        return role, "No postings to take a title from, so the requested role name is used."
    wanted = _title_key(choice or "")
    for title, n in candidates:
        if _title_key(title) == wanted:
            return title, f"Used in {qty(n, 'posting')}."
    title, n = candidates[0]
    return title, f"Most common title, used in {qty(n, 'posting')}."


# ---------- Recommendations ----------
def build_salary_band(pay: dict) -> SalaryBand:
    n = pay["postings_with_pay"]
    base = {"currency": pay["currency"], "period": pay["period"], "based_on_postings": n}
    if n == 0:
        return SalaryBand(**base, note="No posting disclosed pay, so no salary band can be suggested.")
    if n < MEDIUM_MIN:
        note = f"Only {qty(n, 'posting')} disclosed pay; treat this band as a rough guide."
    elif pay_is_mixed(pay):
        note = "Pay varies a lot between postings; the band is the middle 50% of disclosed pay."
    else:
        note = "The band is the middle 50% of disclosed pay."
    return SalaryBand(**base, low=pay["p25"], median=pay["median"], high=pay["p75"], note=note)


def build_recommendations(analysis: dict, job_title: str, title_reason: str) -> Recommendations:
    return Recommendations(
        job_title=job_title,
        title_reason=title_reason,
        salary_band=build_salary_band(analysis["compensation"]),
        top_skills=[
            SkillRecommendation(skill=s["skill"], postings=s["count"], share=s["share"])
            for s in analysis["skills"]["top"][:MAX_RECOMMENDED_SKILLS]
        ],
    )


# ---------- Hiring outlook (simple, explainable rules) ----------
def compute_outlook(analysis: dict) -> HiringOutlook:
    """Classify demand from Adzuna's primary-title count, freshness and employer spread."""
    total = analysis["postings_analysed"]
    search = analysis.get("search", {})
    if search.get("fetch_failed") or total == 0:
        return HiringOutlook(
            label="Competitive",
            reason="No postings could be analysed, so this is a neutral default and not a finding.",
        )
    if total < MIN_POSTINGS:
        return HiringOutlook(
            label="Competitive",
            reason=f"Only {qty(total, 'posting')} found, too few to judge; this is a neutral default.",
        )

    fresh = analysis["demand"]["recency"]["share_last_14_days"]
    distinct = analysis["demand"]["employers"]["distinct"]
    counts = analysis.get("market_counts_by_title", {})
    titles = (search.get("final_plan") or {}).get("title_variants") or [""]
    primary_title = titles[0]
    market_size = max(0, int(counts.get(primary_title, 0) or 0))

    high_demand = (
        market_size >= 200
        and fresh is not None
        and fresh >= FRESH_SHARE
        and distinct >= 20
    )
    moderate_demand = (
        market_size >= BIG_VOLUME
        or (market_size >= 25 and fresh is not None and fresh >= 0.5)
        or (distinct >= MANY_EMPLOYERS and market_size >= MEDIUM_VOLUME)
    )
    if high_demand:
        label, verdict = "Hard to fill", "demand is high"
    elif moderate_demand:
        label, verdict = "Competitive", "demand is meaningful but below the hard-to-fill threshold"
    else:
        label, verdict = "Favourable", "demand is modest"

    parts = [
        f"Adzuna reports {qty(market_size, 'posting')} for the primary title",
        f"{qty(total, 'relevant posting')} analysed",
    ]
    if fresh is not None:
        parts.append(f"{pct(fresh)} posted in the last 14 days")
    parts.append(f"{qty(distinct, 'employer')} hiring")
    threshold = (
        "Hard-to-fill requires at least 200 primary-title listings, "
        "60% posted in the last 14 days, and 20 distinct employers."
    )
    return HiringOutlook(label=label, reason=f"{', '.join(parts)}; {verdict}. {threshold}")


# ---------- Data warning ----------
def build_warning(analysis: dict) -> str | None:
    """Visible caveats for thin evidence and the truncated descriptions used for skills."""
    total = analysis["postings_analysed"]
    search = analysis.get("search", {})
    retries = search.get("retries_used", 0)
    warning = ""
    if search.get("fetch_failed"):
        warning = "The job search failed on every call, so this brief has no market data."
    elif total == 0:
        warning = f"No relevant postings were found after {qty(retries, 'broadening retry', 'broadening retries')}, so this brief has no market data."
    elif total < MIN_POSTINGS:
        warning = (
            f"Only {qty(total, 'relevant posting')} found after "
            f"{qty(retries, 'broadening retry', 'broadening retries')} (we wanted at least {MIN_POSTINGS}). "
            "Treat every finding as directional."
        )
    elif retries:
        warning = (
            f"The search was broadened {qty(retries, 'time')} (wider dates, looser titles or a wider "
            "location) to find enough postings, so results may cover more than the original request."
        )
    if warning:
        return f"{warning} {SKILL_TRUNCATION_WARNING}"
    return SKILL_TRUNCATION_WARNING


# ---------- Summary: template, facts for the LLM, and a check of the LLM's text ----------
def template_summary(role: str, location: str, analysis: dict, outlook: HiringOutlook) -> str:
    """A safe summary made from the numbers. Used when the LLM fails or breaks the rules."""
    total = analysis["postings_analysed"]
    if total == 0:
        return (
            f"No relevant postings were found for {role} in {location}, so there is no market data to summarise. "
            "Try a broader job title or location."
        )
    pay, skills = analysis["compensation"], analysis["skills"]["top"]
    first = f"We analysed {qty(total, 'posting')} for {role} in {location}; {pct(pay['share_with_pay'])} of them disclose pay."
    if pay["postings_with_pay"]:
        cur = pay["currency"]
        second = (
            f"Median pay is {money(pay['median'], cur)} per year "
            f"(middle 50%: {money(pay['p25'], cur)} to {money(pay['p75'], cur)})."
        )
    else:
        second = "No pay was disclosed, so we cannot give a salary figure."
    names = ", ".join(s["skill"] for s in skills[:3])
    third = f"The most requested skills are {names}; the hiring outlook is {outlook.label}." if names else f"The hiring outlook is {outlook.label}."
    return f"{first} {second} {third}"


def facts_text(role: str, location: str, insights: list[Insight], outlook: HiringOutlook,
               warning: str | None) -> str:
    """Everything the LLM may use. Its summary may only contain numbers found in this text."""
    lines = [f"Role: {role}", f"Location: {location}"]
    lines += [f"- {i.text} [confidence: {i.confidence}]" for i in insights]
    lines.append(f"Hiring outlook: {outlook.label}. {outlook.reason}")
    if warning:
        lines.append(f"DATA WARNING: {warning}")
    return "\n".join(lines)


_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    return {m.group().replace(",", "").rstrip(".") for m in _NUMBER.finditer(text or "")}


def count_sentences(text: str) -> int:
    return len([s for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s.strip()])


def check_summary(summary: str, facts: str) -> str | None:
    """Return None if the LLM summary is fine, or a short reason it was rejected."""
    text = (summary or "").strip()
    if not text:
        return "the summary was empty"
    sentences = count_sentences(text)
    if not 2 <= sentences <= 3:
        return f"the summary had {qty(sentences, 'sentence')} (need 2 to 3)"
    unknown = numbers_in(text) - numbers_in(facts)
    if unknown:
        return f"the summary used numbers that are not in the facts ({', '.join(sorted(unknown))})"
    return None


# ---------- Markdown ----------
def _cell(text: str) -> str:
    safe = escape(str(text), quote=False).replace("\\", "\\\\")
    for character in "`*_[]()!":
        safe = safe.replace(character, f"\\{character}")
    return safe.replace("|", "/").replace("\n", " ")


def _evidence_markdown(insight: Insight) -> str:
    links = []
    for item in insight.evidence:
        title = _cell(item.title or item.id)
        url = item.url or ""
        if urlsplit(url).scheme in {"http", "https"} and urlsplit(url).netloc:
            links.append(f"[{title}]({quote(url, safe=':/?&=#%')})")
        else:
            links.append(f"{title} (`{_cell(item.id)}`)")
    return ", ".join(links)


def render_markdown(brief: MarketBrief) -> str:
    rec, out, notes = brief.recommendations, brief.hiring_outlook, brief.run_notes
    band = rec.salary_band
    lines = [f"# Talent Market Brief: {_cell(brief.role)}, {_cell(brief.location)}", ""]
    if brief.data_warning:
        lines += [f"> **Warning:** {brief.data_warning}", ""]

    lines += ["## Summary", "", _cell(brief.summary), ""]
    if brief.model_warning:
        lines += [f"> **Model note:** {_cell(brief.model_warning)}", ""]
    lines += [f"## Hiring outlook: {out.label}", "", out.reason, ""]

    lines += ["## Insights", "", "| Insight | Confidence | Postings behind it | Evidence |", "|---|---|---|---|"]
    lines += [
        f"| {_cell(i.text)} | {i.confidence} | {i.evidence_count} | {_evidence_markdown(i)} |"
        for i in brief.insights
    ]
    lines.append("")

    lines += ["## Recommendations", ""]
    title_line = f"- **Suggested job title:** {_cell(rec.job_title)}"
    lines.append(f"{title_line} ({_cell(rec.title_reason)})" if rec.title_reason else title_line)
    if band.median is not None:
        lines.append(
            f"- **Salary band:** {money(band.low, band.currency)} to {money(band.high, band.currency)} per year "
            f"(median {money(band.median, band.currency)}; based on {qty(band.based_on_postings, 'posting')}). {band.note}"
        )
    else:
        lines.append(f"- **Salary band:** not available. {_cell(band.note)}")
    if rec.top_skills:
        skills = "; ".join(f"{s.skill} ({qty(s.postings, 'posting')}, {pct(s.share)})" for s in rec.top_skills)
        lines.append(f"- **Lead the job description with:** {_cell(skills)}")
    else:
        lines.append("- **Lead the job description with:** no skills could be found in the postings.")
    lines.append("")

    lines += ["## Run notes", "", "**Questions asked and answers given**", ""]
    lines += [f"- {_cell(qa)}" for qa in notes.questions_and_answers] or ["- None. The request was clear."]
    lines += ["", f"**Postings analysed:** {notes.postings_analysed}", "", "**Assumptions**", ""]
    lines += [f"- {_cell(a)}" for a in notes.assumptions] or ["- None."]
    lines += ["", "**Other notes**", ""]
    lines += [f"- {_cell(n)}" for n in notes.notes] or ["- None."]
    lines += [
        "",
        "---",
        f"*Confidence tags: High = {HIGH_MIN}+ postings behind the finding; "
        f"Medium = {MEDIUM_MIN} to {HIGH_MIN - 1}; Low = fewer than {MEDIUM_MIN}. "
        "Pay findings drop one level when pay is spread widely. "
        "Skill findings are Low confidence because descriptions may be truncated. "
        "The hiring outlook is a demand-side estimate; Adzuna cannot tell us how many candidates exist.*",
        "",
    ]
    return "\n".join(lines)
