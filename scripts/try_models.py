"""Test which Gemini models really work on your key (one tiny request each).

Usage (from the project root):
    python -m scripts.try_models
"""
import time

from src.scout.llm import get_llm

CANDIDATES = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
    "gemini-2.5-flash",
]


def main() -> None:
    for name in CANDIDATES:
        start = time.perf_counter()
        try:
            reply = get_llm(name).invoke("Reply with the single word OK.")
            print(f"OK    {name:<26}{time.perf_counter() - start:4.1f}s  {str(reply.content)[:20]!r}")
        except Exception as e:
            print(f"FAIL  {name:<26}{type(e).__name__}: {str(e)[:110]}")


if __name__ == "__main__":
    main()
