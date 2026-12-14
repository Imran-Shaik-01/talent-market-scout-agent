"""Try the graph in the terminal.

Usage:
    python -m scripts.try_graph "Data Analyst" "Bangalore"
    python -m scripts.try_graph "Engineer" "Texas" --approve-plan
    python -m scripts.try_graph "Data Analyst" "Bangalore" --full
    python -m scripts.try_graph "Data Analyst" "Bangalore" --save samples/clear_request
"""
import argparse
import json
import uuid
from pathlib import Path

from langgraph.types import Command

from src.scout.graph import build_graph
from src.scout.planning import qty

EDIT_KEYS = {
    "titles": "title_variants", "title_variants": "title_variants",
    "location": "location",
    "country": "country",
    "days": "max_days_old", "max_days_old": "max_days_old",
    "target": "target_postings", "target_postings": "target_postings",
}


def parse_edits(text: str) -> dict:
    """Turn 'location=Pune; days=14' into a dict of plan edits."""
    edits = {}
    for part in text.split(";"):
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        field = EDIT_KEYS.get(key.strip().lower())
        if field and value.strip():
            edits[field] = value.strip()
    return edits


def pct(x) -> str:
    return "n/a" if x is None else f"{x:.0%}"


def num(x) -> str:
    return "n/a" if x is None else f"{x:,.0f}"


def print_analysis(a: dict) -> None:
    demand, pay, skills = a["demand"], a["compensation"], a["skills"]
    rec, emp = demand["recency"], demand["employers"]
    print("\n--- Analysis ---")
    print(f"Postings analysed: {a['postings_analysed']} ({qty(a['batches'], 'batch')})")
    print(f"Recency: median age {rec['median_age_days']} days; "
          f"{pct(rec['share_last_14_days'])} posted in the last 14 days")
    tops = ", ".join(f"{e['employer']} ({e['postings']})" for e in emp["top"][:5]) or "none"
    print(f"Top employers: {tops}  [top 5 hold {pct(emp['top_5_share'])} of postings that name an employer]")
    print(f"Pay: {pay['postings_with_pay']}/{pay['postings_total']} disclose pay ({pct(pay['share_with_pay'])}); "
          f"median {num(pay['median'])} {pay['currency']}/year; "
          f"middle 50%: {num(pay['p25'])} to {num(pay['p75'])}")
    top_skills = ", ".join(f"{s['skill']} ({s['count']})" for s in skills["top"][:10]) or "none"
    print(f"Top skills (once per posting): {top_skills}")
    ex = skills["extraction"]
    print(f"Skills source: {ex['llm_postings']} postings by LLM, "
          f"{ex['keyword_fallback_postings']} by keyword fallback")


def save_outputs(folder: str, final: dict) -> None:
    """Write brief.json, brief.md and questions.md (used for the sample runs)."""
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    (out / "brief.json").write_text(json.dumps(final["brief"], indent=2, default=str) + "\n")
    (out / "brief.md").write_text(final["brief_markdown"])
    asked = final.get("qa_history") or []
    lines = ["# Clarifying questions asked", ""]
    lines += [f"- {qa}" for qa in asked] or ["No clarifying questions were needed. The request was clear."]
    (out / "questions.md").write_text("\n".join(lines) + "\n")
    print(f"\nSaved brief.json, brief.md and questions.md in {out}/")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("role", nargs="?")
    parser.add_argument("location", nargs="?")
    parser.add_argument("--approve-plan", action="store_true",
                        help="pause so you can approve or edit the search plan")
    parser.add_argument("--full", action="store_true", help="print the full analysis as JSON")
    parser.add_argument("--save", metavar="FOLDER", help="save the brief (JSON + Markdown) in this folder")
    args = parser.parse_args()
    role = args.role or input("Role: ")
    location = args.location or input("Location: ")

    graph = build_graph()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}  # new thread per run

    graph.invoke(
        {"role": role, "location": location, "require_plan_approval": args.approve_plan},
        config,
    )

    while True:
        snapshot = graph.get_state(config)
        if not snapshot.next:
            break
        payload = snapshot.tasks[0].interrupts[0].value
        if payload["type"] == "clarify":
            print("\n--- The agent needs more info ---")
            answers = []
            for i, question in enumerate(payload["questions"], 1):
                answers.append(input(f"{i}. {question}\n   > "))
            graph.invoke(Command(resume=answers), config)
        elif payload["type"] == "approve_plan":
            print("\n--- Please review the search plan ---")
            for key, value in payload["plan"].items():
                print(f"  {key}: {value}")
            text = input("Press Enter to approve, or edit "
                         "(e.g. location=Pune; days=14; titles=A, B)\n   > ")
            if not text.strip():
                resume = "approve"
            else:
                resume = parse_edits(text)
                if not resume:
                    print("   Could not understand that. Use: days=14; location=Pune; titles=A, B")
                    continue  # ask again
            graph.invoke(Command(resume=resume), config)

    final = graph.get_state(config).values
    print("\n--- Done ---")
    print("Role:     ", final.get("role"))
    print("Location: ", final.get("location"))
    print("Final plan:", final.get("search_plan"))
    print("Retries used:", final.get("retry_count"))
    print("Relevant postings kept:", len(final.get("postings", [])))
    if final.get("fetch_errors"):
        print("Fetch errors:", final["fetch_errors"])
    if final.get("analysis"):
        print_analysis(final["analysis"])
        if args.full:
            print(json.dumps(final["analysis"], indent=2, default=str))
    if final.get("brief_markdown"):
        print("\n--- Market brief ---\n")
        print(final["brief_markdown"])
        if args.save:
            save_outputs(args.save, final)

    print("\nRun notes:")
    for note in final.get("run_notes", []):
        print(" -", note)


if __name__ == "__main__":
    main()