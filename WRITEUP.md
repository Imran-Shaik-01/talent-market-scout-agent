# Talent Market Scout Agent

## Architecture

The application is a LangGraph `StateGraph`. Each node owns one step, while conditional edges make the two expected decisions explicit. `MemorySaver` preserves interrupted state for one process; the API's in-memory run registry means the service must run with one worker.

```mermaid
flowchart TD
    A[intake] --> B[check_clarity]
    B -->|ambiguous| C[ask_user: interrupt]
    C --> B
    B -->|clear| D[plan_search]
    D -->|approval enabled| E[review_plan: interrupt]
    E --> F[fetch_postings]
    D -->|approval skipped| F
    F -->|too few, fewer than 2 retries| G[broaden]
    G --> F
    F -->|enough, failed, or retries exhausted| H[prepare_analysis]
    H --> I[analyse_batch: Send fan-out]
    I --> J[merge_analysis]
    H -->|no postings| J
    J --> K[write_brief]
```

### AgentState field guide

| Field | Type / reducer | Purpose |
|---|---|---|
| `role`, `location` | `str` | Requested job and search region; may be clarified. |
| `seniority`, `work_mode`, `currency` | optional `str` | Optional request details. Seniority is added to a title query; work mode is explicitly unsupported by the Adzuna filter; currency conversion is not performed. |
| `require_plan_approval` | `bool` | Controls the optional search-plan pause. |
| `needs_clarification` | `bool` | Routes to the clarify interrupt or search planning. |
| `clarifying_questions`, `clarifying_answers` | `list[str]` | Current question round and its answers. |
| `qa_history` | `list[str]`, append reducer | Preserves every question/answer pair across clarification rounds. |
| `clarify_rounds` | `int` | Caps clarification at two rounds. |
| `search_plan` | `dict` of `SearchPlan` | Titles, location, country, date window, and target count. |
| `postings` | `list[dict]` | Deduplicated, relevant Adzuna postings collected across searches. |
| `retry_count` | `int` | Number of broaden-and-fetch retries, capped at two. |
| `fetch_errors` | `list[str]`, append reducer | Sanitized API errors; never contains request credentials. |
| `fetch_failed` | `bool` | True when every call in the latest fetch attempt failed. |
| `variant_totals` | `dict[str, int]` | Adzuna's total count by exact title query; used as the demand-volume signal. |
| `batch_results` | `list[dict]`, append reducer | One structured skill-extraction result per parallel batch. |
| `analysis` | `dict` | Deterministic demand, compensation, and skills metrics. |
| `brief` | `dict` | Pydantic-validated final JSON brief. |
| `brief_markdown` | `str` | Readable Markdown rendered from the validated brief. |
| `run_notes` | `list[str]`, append reducer | Decisions, fallbacks, errors, and applied assumptions for transparency. |

`JobPosting`, `SearchPlan`, LLM response schemas, and the final brief are Pydantic models. The model extracts skills per posting and writes the short summary/chooses a title from fetched postings. The brief's counts, salary statistics, evidence IDs, and recommendations are computed in Python; a number validator rejects invented summary figures.

### Tool-calling boundary

The model requests `search_jobs` calls and chooses the title text and page numbers. Python executes those requests, forces the approved location/country/date window, bounds pages and call count, removes duplicates, filters irrelevant titles, and fills missing baseline title searches. The implementation does not feed API results back to the model as `ToolMessage`s or use a `ToolNode`; it is a bounded model-planned call step, not a fully conversational tool loop. This is intentionally stated so the control boundary is clear.

## Human-in-the-loop

The graph pauses with `interrupt()` before doing work that depends on a reply. The UI/API resumes using `Command(resume=...)` and the same `thread_id`, backed by `MemorySaver`. A maximum of two clarification rounds prevents loops. Vague answers are recorded as unresolved input rather than described as applied assumptions. A changed role or location is recorded as an explicit refinement; the assumptions list stays empty unless the code truly applies a default. The optional second pause permits users to approve or edit the plan.

## Output quality and confidence

The market outlook uses Adzuna's reported count for the primary title rather than the fetched sample size, which is target-capped. The rules are deliberately explainable: **Hard to fill** requires at least 200 primary-title listings, at least 60% of analyzed postings from the last 14 days, and at least 20 distinct employers. **Competitive** is used when the market count is at least 50, or when the count is at least 25 with at least half the postings recent. Other sufficiently sampled markets are **Favourable**; fewer than 15 analyzed postings receive a neutral Competitive label. These are demand-side thresholds, not a candidate-supply estimate.

Confidence is High at 30+ postings, Medium at 10–29, and Low below 10. Pay findings can drop a level when the middle-50% range is wide. Skill insights are always Low confidence because Adzuna descriptions may be truncated. Every insight carries up to three real posting examples with title, company, ID, and a source link when available. Markdown and the UI expose those examples, and the API also offers a CSV of the analyzed postings.

The existing checked-in samples are snapshots generated before these evidence and outlook changes. Regenerate them with `python -m scripts.make_samples` using working API keys before presenting the final build. Their current figures show why refresh matters: the Bangalore sample reports 106 analyzed postings and the Dallas sample 172; both previously received Hard to fill. Dallas had 144 of 172 postings with Adzuna-estimated pay, and skill results included broad labels such as AI and Analytics. Those figures are historical sample evidence, not validation of the revised thresholds.

## Failure modes and protections

- Adzuna errors include only exception type/status, never the URL with API credentials.
- API and LLM failures are bounded and recorded. A fallback model or rule-based/template fallback is made visible in the brief.
- Rate-limit pause state is process-wide but short (45 seconds); retry waits are bounded. Persistent multi-user throttling would need shared, per-user state.
- Missing, estimated, inconsistent, and implausible salaries are excluded or labeled; salary currency is never silently converted.
- Generic category phrases are excluded from skill counts. Specific skills can still be missed because descriptions are snippets and extraction is model-assisted.
- Production mode requires a long API access token and hides interactive API docs. Keep that token out of public frontend bundles.
- `MemorySaver` and the API run registry are process-local. Do not run multiple API workers; restarts lose paused runs.

## What is next

Validate outlook thresholds against fresh, varied Adzuna searches; refresh the sample artifacts; publish the demo and deployment links; add persistent checkpoint storage and per-user rate limiting; and consider a real `ToolNode` loop if the model should react to each page's returned count.
