"""Check the Gemini key and model with one tiny call.

Usage:
    python -m scripts.try_llm
"""
import os

from src.scout.llm import DEFAULT_MODEL, get_llm


def main() -> None:
    print("Model:", os.getenv("GEMINI_MODEL", DEFAULT_MODEL))
    try:
        reply = get_llm().invoke("Reply with the single word OK.")
        print("Reply:", reply.content)
    except Exception as e:
        print("FAILED:", type(e).__name__)
        print(str(e)[:1500])


if __name__ == "__main__":
    main()
