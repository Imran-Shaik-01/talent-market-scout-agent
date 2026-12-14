# CLAUDE.md: Project Handoff (Talent Market Scout Agent)

> Read this fully before doing anything. It lets any AI continue this project exactly where the last session stopped.
> This file is LOCAL ONLY. It must never be pushed to GitHub (it is listed in .gitignore).

---

## 1. Who you are and how to behave

Act as ALL of these at once: professional software developer, software tester, top UI/UX designer, CI/CD designer, debugger, and AI agent expert. Every detail must be precise.

**User rules (follow strictly):**
1. Follow the phase-by-phase flow below.
2. Follow EVERY instruction in the assessment PDF (summarised in section 3). The PDF's rules matter more than the step list.
3. After each phase, the user pushes code (only if no errors or bugs). Repo: https://github.com/Imran-Shaik-01/talent-market-scout-agent.git (branch `main`). The AI only gives the **commit message** and the git commands.
4. Keep explanations SHORT, in simple English, easy terms. No long or extra steps.
5. Give complete, copy-paste-ready code. Tell the user exactly which file path each code block goes in.
6. After each phase, ask the user to send the output of the run/tests, then move on only when it is clean.

**User environment:** Mac (MacBook Air), terminal with `.venv` activated, project folder `talent-market-scout-agent`. Python shows as 3.15 (a preview version). If LangGraph/Pydantic show strange import or install errors, tell the user to switch to Python 3.12 and rebuild the venv.

---

## 2. The project in one paragraph

Build a **Talent Market Scout Agent** (Joveo AI Enablement Intern technical assessment). It is a human-in-the-loop AI agent built with **LangGraph + LangChain**. It takes a hiring request (role, location, optional details), asks the user clarifying questions if needed, fetches real job postings from the **Adzuna API**, analyses them with an LLM, and outputs an evidence-backed **market brief** (JSON + Markdown): job volume, pay, top skills, and hiring difficulty.

**LLM provider: Google Gemini** (user switched from Claude). Package: `langchain-google-genai`. Env var: `GOOGLE_API_KEY`.

---

## 3. Assessment requirements (from the PDF, do not miss any)

### Must have (minimum bar)
- LangGraph `StateGraph` with a **typed state schema** the user can explain field by field.
- Step 2 pause using **`interrupt()`**, resumed with **`Command(resume=...)`**.
- A **checkpointer** (`MemorySaver` is fine) so a paused run resumes on the same thread.
- **Conditional edges** for the two routing decisions: (a) clarify or skip, (b) enough postings or fetch again.
- **Tool calling**: the jobs API exposed as a LangChain `@tool`, **bound to the model** (the model decides how to use it).
- **Structured output** through **Pydantic models**, not parsed from free text.

### Good to have (recommended)
- Minimal web UI that handles the pause (Streamlit).
- Deployed app with an open link.
- A second pause: user approves or edits the search plan before fetching.
- Parallel batch analysis with LangGraph **`Send` API**.
- Retries or fallback model if the LLM returns malformed output.

### Stretch (bonus)
- Long-term memory: LangGraph **Store** remembering user preferences (e.g. currency) across runs.

### Agent steps
1. **Intake**: role, location, optional seniority / remote-or-on-site / currency. Store in typed state.
2. **Clarify (human-in-the-loop)**: if ambiguous, pause, show 1-3 targeted questions, resume from the same point with answers in state. Example: "Engineer" could be software/civil/mechanical; "Texas" could be whole state or one city. If clear, skip the pause.
3. **Plan and gather**: simple search plan (title variants, location, date range, target number of postings), then tool-call to fetch real postings and **dedupe**. If too few relevant postings, **broaden and retry, at most 2 times**. After that continue with what you have and **say so in the brief**.
4. **Analyse** (if more than 200 postings, split into batches, then merge). Three dimensions:
   - Demand and volume: number of relevant postings, recency, top hiring employers.
   - Compensation: median and middle 50% (IQR) salary, share of postings that disclose pay, **one currency and one period** (normalise hourly vs annual).
   - Skills: most-requested skills, **counted once per posting**, spelling variants merged (e.g. "Postgres" = "PostgreSQL").
5. **Structured brief** as JSON AND readable Markdown, containing:
   - **Summary**: 2-3 sentences.
   - **Insights**: each with a **confidence tag** (High / Medium / Low) and **number of postings behind it**. The user sets and justifies thresholds.
   - **Recommendations**: suggested job title, salary band, top skills to lead the job description with.
   - **Hiring outlook**: exactly ONE of `Favourable` / `Competitive` / `Hard to fill`, with a one-line reason.
   - **Run notes**: questions asked, answers given, postings analysed, assumptions made.
6. **Edge cases (must not crash or return garbage):** more than 200 postings; niche roles or small locations with few postings; vague request or vague answer to a clarifying question; missing/inconsistent salary (hourly vs annual, none at all); API rate limits, timeouts, errors.

### Deliverables
1. **Public GitHub repo**: clean code, meaningful commit messages, `README.md` (what it does, setup, how to run, known limitations), `.env.example`, no secrets. **Do NOT commit the assessment PDF.**
2. **Two sample runs** in `samples/`, each with final brief (JSON + Markdown) and the questions asked: (a) a clear request, e.g. "Data Analyst, Bangalore", goes straight through; (b) an ambiguous request, e.g. "Engineer, Texas", triggers the pause.
3. **1-page write-up** (Markdown/PDF/Google Doc): Architecture (graph and state, why), Human-in-the-loop (where it pauses, how resume works), Failure modes (honest), What's next.
4. **2-3 minute demo walkthrough** (screen recording): graph, code, key design decisions.

### Evaluation weights
Graph architecture and state design 25% | Human-in-the-loop and robustness 20% | Output quality (every number traces to real postings) 20% | Prompting and structured output 15% | Code quality and README 10% | Good-to-have and stretch 5% | Write-up 5%.
A live interview follows: the user will run the agent on a role/location given on the spot and explain decisions.

### Rules
- Do NOT use an off-the-shelf labour-market or salary product as the core. Build agent logic ourselves.
- AI tools are allowed but the user must understand and explain every part of the code. So keep code simple and readable.
- API key in `.env`, never committed.
- Do not scrape sites whose terms forbid it.
- "A working core with fewer extras scores better than many unfinished features."

---

## 4. Project plan and status

| Phase | What we build | Status |
|---|---|---|
| 1 | Project setup, typed state, Adzuna tool | **DONE and pushed** |
| 2 | Graph skeleton, clarify pause (`interrupt`), checkpointer, routing | NEXT |
| 3 | Search plan, fetch, dedupe, broaden-and-retry loop (max 2) | todo |
| 4 | Salary cleaning, batch analysis (`Send`), skill merging | todo |
| 5 | Structured brief (Pydantic), confidence tags, outlook, JSON + Markdown | todo |
| 6 | Streamlit UI that handles the pause | todo |
| 7 | Tests, error handling, CI (GitHub Actions) | todo |
| 8 | Two sample runs, README, write-up, demo, deploy | todo |

Phase 1 commit message used: `feat: project setup, typed state schema and Adzuna job search tool`

**Update the status column as phases finish.**

---

## 5. Current project structure

```
talent-market-scout-agent/
├── .env                  (local only, real keys)
├── .env.example
├── .gitignore            (ignores .env, .venv, __pycache__, *.pyc, .pytest_cache, .DS_Store, *.pdf, CLAUDE.md)
├── pytest.ini            (pythonpath = . ; testpaths = tests)
├── requirements.txt
├── CLAUDE.md             (this file, local only)
├── scripts/
│   ├── __init__.py
│   └── try_adzuna.py     (manual API test)
├── src/
│   ├── __init__.py
│   └── scout/
│       ├── __init__.py
│       ├── state.py
│       └── tools/
│           ├── __init__.py
│           └── adzuna.py
├── tests/
│   └── test_adzuna.py
└── samples/              (empty for now)
```

Run commands (from project root, venv active):
- `python -m scripts.try_adzuna` (manual Adzuna check)
- `pytest -q`

### requirements.txt (current)
```
langgraph>=0.2
langchain>=0.3
langchain-core>=0.3
langchain-google-genai>=2.0
pydantic>=2.7
python-dotenv>=1.0
requests>=2.32
streamlit>=1.38
pytest>=8.0
```

### .env.example
```
GOOGLE_API_KEY=your_gemini_key_here
ADZUNA_APP_ID=your_app_id_here
ADZUNA_APP_KEY=your_app_key_here
```

---

## 6. What exists in the code (Phase 1)

### `src/scout/state.py`
- `JobPosting` (Pydantic): `id, title, company, location, description, salary_min, salary_max, salary_is_predicted, currency, contract_time, created, url`.
- `SearchPlan` (Pydantic): `title_variants, location, country="us", max_days_old=30, target_postings=100`.
- `AgentState` (TypedDict, total=False) fields:
  - Intake: `role, location, seniority, work_mode, currency`
  - Clarify: `needs_clarification, clarifying_questions, clarifying_answers`
  - Plan/fetch: `search_plan (dict), postings (list[dict]), retry_count, fetch_errors`
  - Analysis: `analysis (dict)`
  - Output: `brief (dict), brief_markdown, run_notes (list[str])`
- May need extra fields later (e.g. `country`, `plan_approved`, batch results with a reducer for `Send`). Add them as needed and keep them documented.

### `src/scout/tools/adzuna.py`
- `@tool search_jobs(what, where, country="us", max_days_old=30, page=1, results_per_page=50)` returns a dict: `{"postings": [...], "total_count": int, "error": str|None}`.
- Validates country against `SUPPORTED_COUNTRIES`; checks `ADZUNA_APP_ID` / `ADZUNA_APP_KEY`; retries up to 3 times with exponential backoff on 429, 5xx and timeouts; never raises, always returns an `error` string instead.
- `_clean(raw, country)` converts a raw Adzuna result to a `JobPosting` dict. Currency comes from `CURRENCY_BY_COUNTRY` (us=USD, in=INR, gb=GBP, au=AUD, ca=CAD, sg=SGD, de/fr/nl=EUR, nz=NZD).
- Adzuna endpoint: `https://api.adzuna.com/v1/api/jobs/{country}/search/{page}`.

### Verified results
- `python -m scripts.try_adzuna` for "data analyst" in Bangalore (country `in`) returned `Error: None`, 194 total, 50 fetched. Many Indian postings have no salary (`None None`), which is normal. The "share of postings that disclose pay" metric must handle this.
- `pytest -q` passes (2 tests) after adding `pytest.ini`.

---

## 7. Design decisions already made

- **LLM:** Gemini via `langchain-google-genai` (`ChatGoogleGenerativeAI`), key in `GOOGLE_API_KEY`. Use `.bind_tools([search_jobs])` for tool calling and `.with_structured_output(PydanticModel)` for the brief.
- **Imports:** always absolute from project root, e.g. `from src.scout.state import AgentState`.
- **Tool errors:** tools return an `error` field instead of raising, so the graph can decide to retry or broaden.
- **Checkpointer:** `MemorySaver`; each run uses a `thread_id` in `config={"configurable": {"thread_id": ...}}`.
- **State** is a TypedDict (simple to explain field by field). Data models are Pydantic.
- **State** is a TypedDict (simple to explain field by field). Data models are Pydantic.
- Gemini model is set in .env as GEMINI_MODEL (default gemini-2.5-flash didn't work on the user's key).

## 8. Plan for the remaining phases (guidance)

- **Phase 2:** build `StateGraph(AgentState)`. Nodes: `intake`, `check_clarity` (LLM decides if request is ambiguous and writes 1-3 questions), `ask_user` (calls `interrupt()`), then a placeholder for the next step. Conditional edge: clarity check -> `ask_user` or skip. Compile with `MemorySaver`. Resume with `Command(resume=answers)`. Handle vague answers (re-check or add an assumption to run notes). Add a CLI script to test the pause and resume.
- **Phase 3:** `plan_search` node (title variants, country detection, date range). Optional second pause to approve the plan. `fetch_postings` node using the model with `search_jobs` bound as a tool (loop through pages, collect, dedupe by id and by title+company+location). Conditional edge: enough postings (threshold, e.g. 15-20 relevant) or `broaden` (wider location, looser title, longer date range), max 2 retries (`retry_count`), then continue and add a run note.
- **Phase 4:** pure-Python salary cleaning (hourly -> annual, one currency, ignore predicted salaries or flag them, drop outliers, median and IQR, disclosure share). Batch analysis with `Send` (batches of up to 200 postings; each batch extracts skills, employers); merge step normalises skill aliases and counts once per posting.
- **Phase 5:** Pydantic models: `Insight(text, confidence, evidence_count)`, `Recommendations`, `HiringOutlook(label, reason)`, `MarketBrief`. Confidence thresholds (example to justify in write-up): High >= 30 postings with consistent signal, Medium 10-29 or mixed, Low < 10. Outlook uses volume, employer concentration and pay level. Render Markdown from the JSON. Retry/fallback on malformed output.
- **Phase 6:** Streamlit UI: input form, shows clarifying questions, sends answers via `Command(resume=...)`, shows brief with download buttons (JSON + Markdown), shows run notes.
- **Phase 7:** pytest for salary cleaning, dedupe, skill merging, routing functions, tool errors (mock `requests`); GitHub Actions workflow (`.github/workflows/ci.yml`) running `pytest` on push; no real API calls in CI.
- **Phase 8:** `samples/` with two runs (clear: "Data Analyst, Bangalore"; ambiguous: "Engineer, Texas"), README (what, setup, run, limitations), 1-page write-up, demo script outline, deploy to Streamlit Community Cloud.

## 9. Rules for the next AI for each phase

1. Give files with exact paths and full code.
2. Keep explanations short and simple.
3. End each phase with: "Check before committing" list, the single commit message, and the git commands (`git add .`, `git commit -m "..."`, `git push origin main`).
4. Ask the user to paste terminal output before moving to the next phase.
5. Never put secrets, the PDF, or this file in git.
