# Talent Market Scout Agent

## Architecture

The agent is a LangGraph `StateGraph` with a typed `AgentState`. Small nodes handle intake, clarification, planning, fetching, analysis, and brief writing. Conditional edges implement the two main decisions: whether to pause for clarification and whether to broaden a search after too few relevant postings. `MemorySaver` is used as the checkpointer so a paused run can resume on the same LangGraph thread.

Adzuna is exposed as a LangChain `@tool` and the model uses it through bound tools. Plain Python cleans and merges the fetched data: it deduplicates postings, filters relevance, normalizes pay, counts skills once per posting, and merges skill aliases. Pydantic models validate structured clarity, skills, and market-brief output. The brief is assembled by code, while Gemini writes only a checked summary and a title choice.

## Human-in-the-loop

The clarifying node pauses with `interrupt()` before any follow-up side effects. The API or CLI returns answers through `Command(resume=...)`, and the graph continues on the same `thread_id`. There is a maximum of two clarification rounds. Vague answers are recorded, and the agent chooses a sensible default rather than asking the same question repeatedly. An optional second pause lets the user approve or edit the search plan before fetching.

## Failure modes

The most important failures are thin or missing Adzuna data, bad or missing salary fields, API rate limits, and malformed LLM output. The system retries API calls and LLM calls, uses rule-based fallbacks, and continues with zero or reduced postings instead of crashing. Pay is normalized to one country currency and an annual period; predicted and inconsistent/outlier salaries are excluded. A visible data warning and low confidence tags keep thin evidence from looking certain. The checks are bounded by rule-based thresholds, but the signals remain approximations: Adzuna snippets can miss skills, and the hiring outlook has no candidate-supply data.

## What is next

Next improvements would be persistent checkpointer/storage for server restarts, a LangGraph `Store` for currency and location preferences, richer salary period detection, stronger relevance ranking, and a deployed public instance with observability and authentication.
