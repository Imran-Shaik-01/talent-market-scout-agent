"""Run the real Gemini clarity check once and print the real error if it fails.

Usage (from the project root):
    python -m scripts.try_clarity
"""
import os

from src.scout.llm import DEFAULT_MODEL
from src.scout.nodes import run_clarity_llm


def main() -> None:
    print("Model:", os.getenv("GEMINI_MODEL", DEFAULT_MODEL))
    state = {"role": "Engineer", "location": "Texas", "clarify_rounds": 0, "qa_history": []}
    try:
        check = run_clarity_llm(state)
        print("OK. is_clear =", check.is_clear)
        print("Questions:", check.questions)
    except Exception as e:
        print("FAILED:", type(e).__name__)
        print(str(e)[:2000])


if __name__ == "__main__":
    main()
