"""Phase 5 node: build the structured market brief (JSON + Markdown)."""
from src.scout.brief import (
    build_insights,
    build_recommendations,
    build_warning,
    check_summary,
    compute_outlook,
    facts_text,
    pick_title,
    render_markdown,
    template_summary,
    title_candidates,
)
from src.scout.llm import call_with_retry, get_llm
from src.scout.state import AgentState, BriefDraft, MarketBrief, RunNotes

LLM_ATTEMPTS = 2  # one retry if the LLM answer is bad


def _brief_prompt(facts: str, candidates: list[str]) -> str:
    titles = "\n".join(f"- {t}" for t in candidates) or "- (none)"
    return f"""You write the summary of a job-market brief for a customer success manager.

FACTS (the only numbers you may use):
{facts}

Candidate job titles:
{titles}

Rules:
- summary: exactly 2 or 3 short sentences about this market, in plain words.
- Use ONLY numbers that appear in FACTS. Never invent numbers, employers or skills.
- Mention the hiring outlook.
- If FACTS has a DATA WARNING, say in the summary that the evidence is thin or the search was broadened.
- job_title: copy ONE title from the candidate list exactly. If the list is empty, write the role name.
"""


def run_brief_llm(facts: str, candidates: list[str]) -> BriefDraft:
    """Ask Gemini for a structured BriefDraft (summary + job title)."""
    llm = get_llm().with_structured_output(BriefDraft)
    prompt = _brief_prompt(facts, candidates)
    result = call_with_retry(lambda: llm.invoke(prompt))
    if result is None:
        raise ValueError("LLM returned no structured output")
    return result


def write_brief(state: AgentState) -> dict:
    analysis = state["analysis"]
    role, location = state.get("role", ""), state.get("location", "")
    postings = state.get("postings", [])
    total = analysis["postings_analysed"]
    notes: list[str] = []

    insights = build_insights(analysis)
    outlook = compute_outlook(analysis)
    warning = build_warning(analysis)
    candidates = title_candidates(postings)
    facts = facts_text(role, location, insights, outlook, warning)

    # The LLM writes the summary. We check it; if it fails twice we use a safe template.
    draft, last_problem = None, ""
    if total:
        for attempt in range(1, LLM_ATTEMPTS + 1):
            try:
                result = run_brief_llm(facts, [title for title, _ in candidates])
            except Exception as e:
                last_problem = f"the LLM call failed ({type(e).__name__})"
                continue
            problem = check_summary(result.summary, facts)
            if problem is None:
                draft = result
                break
            last_problem = problem
            notes.append(f"Brief attempt {attempt} rejected: {problem}.")
        if draft is None:
            notes.append(f"Summary: used a template instead of the LLM ({last_problem}).")
    summary = draft.summary.strip() if draft else template_summary(role, location, analysis, outlook)

    job_title, title_reason = pick_title(draft.job_title if draft else None, candidates, role)
    recommendations = build_recommendations(analysis, job_title, title_reason)
    notes.append(
        "The hiring outlook is a demand-side estimate (listings, freshness, number of employers); "
        "Adzuna gives no data on how many candidates exist."
    )

    # Run notes: questions, postings analysed, assumptions, and everything else that happened.
    all_notes = list(state.get("run_notes", [])) + notes
    prefix = "Assumption:"
    assumptions = [n[len(prefix):].strip() for n in all_notes if n.startswith(prefix)]
    other = [n for n in all_notes if not n.startswith(prefix)]

    brief = MarketBrief(
        role=role,
        location=location,
        summary=summary,
        data_warning=warning,
        insights=insights,
        recommendations=recommendations,
        hiring_outlook=outlook,
        run_notes=RunNotes(
            questions_and_answers=list(state.get("qa_history", [])),
            postings_analysed=total,
            assumptions=assumptions,
            notes=other,
        ),
    )
    return {
        "brief": brief.model_dump(),
        "brief_markdown": render_markdown(brief),
        "run_notes": notes,
    }
