"""Run the whole agent once with the REAL APIs and print where the time goes.

Usage (from the project root):
    python -m scripts.time_graph "Data Analyst" "Bangalore"

If the agent pauses to ask questions, this script answers with blanks (defaults).
"""
import sys
import time
import uuid

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from src.scout import llm
from src.scout.graph import build_graph

llm_calls: list[float] = []   # seconds taken by each Gemini request
errors: list[str] = []        # the real Gemini error messages
sleeps: list[float] = []      # seconds spent in time.sleep (rate-limit and API retry waits)
FALLBACK_WORDS = ("failed", "fallback", "template", "paused", "rejected", "skipped")


def install_probes() -> None:
    """Count and time every Gemini request, record errors, and time every sleep."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    original_generate = ChatGoogleGenerativeAI._generate

    def timed_generate(self, *args, **kwargs):
        start = time.perf_counter()
        try:
            return original_generate(self, *args, **kwargs)
        except Exception as e:
            errors.append(f"[{self.model}] {type(e).__name__}: {str(e)[:350]}")
            raise
        finally:
            llm_calls.append(time.perf_counter() - start)

    ChatGoogleGenerativeAI._generate = timed_generate

    original_sleep = llm.time.sleep

    def timed_sleep(seconds):
        sleeps.append(seconds)
        return original_sleep(seconds)

    llm.time.sleep = timed_sleep


def run_timed(role: str, location: str) -> None:
    graph = build_graph(MemorySaver())
    config = {"configurable": {"thread_id": uuid.uuid4().hex}}
    graph_input = {"role": role, "location": location}
    started = last = time.perf_counter()
    print(f"Request: {role}, {location}\n")
    print(f"{'step':<20}{'seconds':>8}")

    while True:
        for chunk in graph.stream(graph_input, config, stream_mode="updates"):
            for node in chunk:
                if node.startswith("__"):
                    continue
                now = time.perf_counter()
                print(f"{node:<20}{now - last:>8.1f}")
                last = now
        snapshot = graph.get_state(config)
        if not snapshot.next:
            break
        pause = snapshot.tasks[0].interrupts[0].value
        print(f"  (paused: {pause['type']}; answering with defaults)")
        if pause["type"] == "clarify":
            graph_input = Command(resume=[""] * len(pause["questions"]))
        else:
            graph_input = Command(resume="approve")

    total = time.perf_counter() - started
    print(f"\nTOTAL: {total:.1f}s")
    print(f"Gemini requests: {len(llm_calls)}, {sum(llm_calls):.1f}s added up (they can overlap)")
    if llm_calls:
        print(f"Slowest Gemini request: {max(llm_calls):.1f}s")
    print(f"Sleeps: {len(sleeps)}, {sum(sleeps):.0f}s in total")
    print(f"LLM paused after rate limit: {llm.is_paused()}")
    print("Models used in order:", llm.model_names())
    for e in errors[:4]:
        print("  Gemini error:", e)

    brief = graph.get_state(config).values.get("brief") or {}
    notes = (brief.get("run_notes") or {}).get("notes", [])
    problems = [n for n in notes if any(w in n.lower() for w in FALLBACK_WORDS)]
    print("\nFallback / failure notes:")
    for n in problems or ["(none)"]:
        print(" -", n)


if __name__ == "__main__":
    install_probes()
    args = sys.argv[1:]
    run_timed(args[0] if args else "Data Analyst", args[1] if len(args) > 1 else "Bangalore")
