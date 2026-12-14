"""Run the two assessment sample requests with the REAL APIs and save them to samples/.

Usage (from the project root):
    python -m scripts.make_samples

Sample A: "Data Analyst, Bangalore"  -> clear, goes straight through.
Sample B: "Engineer, Texas"          -> ambiguous, pauses to ask questions.
The answers for sample B are scripted so the run can be repeated.
"""
import json
import pathlib
import uuid

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from src.scout.graph import build_graph

SAMPLES = [
    ("01_clear_data_analyst_bangalore", "Data Analyst", "Bangalore"),
    ("02_ambiguous_engineer_texas", "Engineer", "Texas"),
]


def scripted_answer(question: str) -> str:
    """Pick a sensible answer from the question's topic."""
    q = question.lower()
    if any(w in q for w in ("city", "where", "location", "state", "texas", "area")):
        return "Dallas, Texas"
    if any(w in q for w in ("type", "kind", "field", "discipline", "software", "civil", "mechanical")):
        return "Software engineer"
    if any(w in q for w in ("senior", "level", "experience")):
        return "Mid-level"
    return "No preference"


def run_one(folder: str, role: str, location: str) -> None:
    graph = build_graph(MemorySaver())
    config = {"configurable": {"thread_id": uuid.uuid4().hex}}
    graph_input = {"role": role, "location": location}
    asked: list[tuple[str, str]] = []

    while True:
        for _ in graph.stream(graph_input, config, stream_mode="updates"):
            pass
        snapshot = graph.get_state(config)
        if not snapshot.next:
            break
        pause = snapshot.tasks[0].interrupts[0].value
        if pause["type"] == "clarify":
            answers = [scripted_answer(q) for q in pause["questions"]]
            asked += list(zip(pause["questions"], answers))
            graph_input = Command(resume=answers)
        else:
            graph_input = Command(resume="approve")

    values = graph.get_state(config).values
    out = pathlib.Path("samples") / folder
    out.mkdir(parents=True, exist_ok=True)
    (out / "brief.json").write_text(json.dumps(values["brief"], indent=2, ensure_ascii=False) + "\n")
    (out / "brief.md").write_text(values["brief_markdown"] + "\n")

    lines = [f"# Questions asked: {role}, {location}", ""]
    if asked:
        lines.append("The agent paused and asked these questions (answers were scripted for repeatability):")
        lines.append("")
        for i, (q, a) in enumerate(asked, 1):
            lines += [f"{i}. **Q:** {q}", f"   **A:** {a}"]
    else:
        lines.append("None. The request was clear, so the agent skipped the pause.")
    (out / "questions.md").write_text("\n".join(lines) + "\n")

    notes = (values["brief"].get("run_notes") or {}).get("notes", [])
    print(f"Saved {out}  (questions asked: {len(asked)})")
    for n in notes:
        if any(w in n.lower() for w in ("failed", "fallback", "template", "paused")):
            print("  WARNING note:", n)


if __name__ == "__main__":
    for folder, role, location in SAMPLES:
        run_one(folder, role, location)
