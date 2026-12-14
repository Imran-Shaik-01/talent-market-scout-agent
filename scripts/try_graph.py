"""Try the graph in the terminal.

Usage:
    python -m scripts.try_graph "Engineer" "Texas"
    python -m scripts.try_graph "Data Analyst" "Bangalore"
"""
import sys
import uuid

from langgraph.types import Command

from src.scout.graph import build_graph


def main() -> None:
    role = sys.argv[1] if len(sys.argv) > 1 else input("Role: ")
    location = sys.argv[2] if len(sys.argv) > 2 else input("Location: ")

    graph = build_graph()
    # A NEW thread_id for every run, so old state never leaks in.
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    graph.invoke({"role": role, "location": location}, config)

    while True:
        snapshot = graph.get_state(config)
        if not snapshot.next:  # nothing left to run, the graph finished
            break
        payload = snapshot.tasks[0].interrupts[0].value
        print("\n--- The agent paused and needs more info ---")
        answers = []
        for i, question in enumerate(payload["questions"], 1):
            answers.append(input(f"{i}. {question}\n   > "))
        graph.invoke(Command(resume=answers), config)

    final = graph.get_state(config).values
    print("\n--- Done ---")
    print("Role:    ", final.get("role"))
    print("Location:", final.get("location"))
    print("Rounds paused:", final.get("clarify_rounds"))
    print("Run notes:")
    for note in final.get("run_notes", []):
        print(" -", note)


if __name__ == "__main__":
    main()