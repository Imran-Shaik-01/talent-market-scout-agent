# Talent Market Scout Agent

A human-in-the-loop AI agent built with **LangGraph + LangChain**. Give it a hiring request (role + location). It asks clarifying questions if the request is ambiguous, fetches real job postings from the **Adzuna API**, analyses them, and writes an evidence-backed **market brief** (JSON + Markdown): job volume, pay, top skills and hiring outlook.

## How it works

```
intake -> check_clarity --(unclear)--> ask_user (interrupt) --+
              |                                                |
              +--(clear)--> plan_search -> fetch_postings <----+
                                              |
                          enough postings? --no (max 2 retries)--> broaden and fetch again
                                              | yes, or retries used up
                           prepare_analysis -> analyse_batch (parallel, Send) -> merge_analysis -> write_brief
```

| Requirement | Where |
|---|---|
| Typed state (`StateGraph`) | `src/scout/state.py` (`AgentState`) |
| Pause with `interrupt()`, resume with `Command(resume=...)` | `ask_user` in `src/scout/nodes.py` |
| Checkpointer so a paused run resumes on the same thread | `MemorySaver`, `src/scout/graph.py` |
| Conditional edges (clarify or skip; enough postings or broaden) | `src/scout/graph.py` |
| Tool calling (Adzuna as a `@tool`, bound to the model) | `src/scout/tools/adzuna.py`, `search_nodes.py` |
| Structured output (Pydantic) | `src/scout/state.py`, `brief.py`, `brief_nodes.py` |
| Parallel batch analysis with `Send` | `src/scout/analysis_nodes.py` |
| Second pause: approve the search plan | `src/scout/search_nodes.py` |
| Retries and a fallback model | `src/scout/llm.py` |

### Design notes

- **Numbers come from code, not from the LLM.** Counts, medians, IQR, pay disclosure and employer shares are computed in plain Python from the fetched postings (`salary.py`, `demand.py`, `skills.py`). The LLM only reads postings to extract skills, and writes the summary and job title. A check rejects any summary containing a number that is not in the computed facts, and a template summary is used instead.
- **Pay:** one currency and one period (hourly, monthly and daily pay are converted to annual). Adzuna's *estimated* salaries are left out of pay figures; only salaries stated in the posting count.
- **Skills** are counted once per posting, and spelling variants are merged (e.g. Postgres = PostgreSQL).
- **Confidence tags:** High = 30 or more postings behind the finding, Medium = 10 to 29, Low = fewer than 10. Pay findings drop one level when pay is spread widely. The thresholds are shown in every brief.
- **Write-up:** see [WRITEUP.md](WRITEUP.md) for architecture, human-in-the-loop, failure modes and next steps.
- **Hiring outlook** is exactly one of Favourable / Competitive / Hard to fill, with a one-line reason. It is a demand-side estimate (volume, freshness, number of employers), because Adzuna has no data about candidate supply.
- **Failures never crash the run.** Every LLM step has a rule-based fallback, and every fallback is written into the run notes. On a rate limit, timeout or missing model, the agent switches to `GEMINI_FALLBACK_MODEL`.

## Setup

Requires Python 3.12 and (for the web UI) Node 20.

```bash
git clone https://github.com/Imran-Shaik-01/talent-market-scout-agent.git
cd talent-market-scout-agent
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # then add your keys
```

Keys needed in `.env`:

- `GOOGLE_API_KEY`: Gemini key from https://aistudio.google.com
- `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`: free keys from https://developer.adzuna.com
- `GEMINI_MODEL` and `GEMINI_FALLBACK_MODEL`: optional. Run `python -m scripts.try_models` to see which models work on your key.

## Run

**Web app** (two terminals):

```bash
# Terminal 1: API
uvicorn src.api.main:app --reload --port 8000

# Terminal 2: UI
cd frontend
cp .env.example .env
npm install
npm run dev          # open http://localhost:5173
```

**Command line** (answers any pause with defaults and prints timing):

```bash
python -m scripts.time_graph "Data Analyst" "Bangalore"
```

**Regenerate the sample runs:**

```bash
python -m scripts.make_samples
```

## Sample runs

- `samples/01_clear_data_analyst_bangalore/`: clear request, no pause.
- `samples/02_ambiguous_engineer_texas/`: ambiguous request; the agent paused, asked 2 questions and resumed.

Each folder has `brief.json`, `brief.md` and `questions.md`.

## Tests

```bash
pytest -q
```

All tests use mocks. No real API calls and no keys are needed, which is what CI runs.

## Known limitations

- **Fetch depth.** The model chooses how many Adzuna pages to fetch, and often takes one page (50 postings). The number of "relevant postings" can therefore be lower than the real market size, and the outlook is only as good as that sample.
- **Short job descriptions.** Adzuna returns shortened descriptions, so skills that appear only later in a posting are missed. Skill percentages are probably lower than reality.
- **Pay is often missing.** In many markets (India especially) few postings state pay. The agent reports the disclosure share and tags pay findings with low confidence instead of guessing.
- **Outlook is demand-only.** There is no data on how many candidates exist.
- **Assumptions in run notes** (for example "assumed mid-level") are written by the LLM and are not always applied to the search.
- **In-memory checkpointer.** `MemorySaver` loses paused runs if the server restarts.
- **Supported countries:** us, in, gb, au, ca, sg, de, fr, nl, nz (the countries Adzuna supports, as configured in `src/scout/tools/adzuna.py`).
- **Long-term memory (Store)** is not implemented.

## Project layout

```
src/scout/   graph, state, nodes, tools, analysis and brief logic
src/api/     FastAPI backend
frontend/    React (Vite) UI that handles the pause
scripts/     manual checks, timing and sample generation
tests/       pytest suite
samples/     the two sample runs
```
