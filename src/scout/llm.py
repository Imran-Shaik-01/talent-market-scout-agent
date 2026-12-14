"""One place to create the LLM (Gemini), plus a safe retry for rate limits."""
import os
import time

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

DEFAULT_MODEL = "gemini-2.5-flash"
RATE_LIMIT_WAITS = (10, 20, 40)  # seconds to wait before each retry
PAUSE_SECONDS = 300  # skip the LLM after rate limiting for the rest of the run

_paused_until = 0.0  # time.monotonic() value; the LLM is skipped until then


class LLMUnavailable(Exception):
    """Raised at once while the LLM is paused, so every step uses its fallback."""

def get_llm() -> ChatGoogleGenerativeAI:
    """Return the Gemini chat model. Reads GOOGLE_API_KEY from .env."""
    return ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
        max_retries=2,
    )


def is_rate_limit(error: Exception) -> bool:
    """True if the error looks like 'too many requests'."""
    text = f"{type(error).__name__} {error}".lower()
    return any(word in text for word in ("ratelimit", "429", "resource_exhausted", "quota"))


def is_daily_quota(error: Exception) -> bool:
    """True if the free daily quota is used up. Waiting cannot fix that."""
    text = f"{type(error).__name__} {error}".lower()
    return "perday" in text or "per day" in text


def pause_llm() -> None:
    global _paused_until
    _paused_until = time.monotonic() + PAUSE_SECONDS


def is_paused() -> bool:
    """True while the LLM is skipped after a rate-limit failure."""
    return time.monotonic() < _paused_until


def reset_pause() -> None:
    global _paused_until
    _paused_until = 0.0


def call_with_retry(fn):
    """Retry rate limits, then pause further calls so the run can use fallbacks."""
    if is_paused():
        raise LLMUnavailable("LLM paused after a rate-limit error")
    for wait in RATE_LIMIT_WAITS:
        try:
            return fn()
        except Exception as e:
            if not is_rate_limit(e):
                raise
            if is_daily_quota(e):
                pause_llm()
                raise
            time.sleep(wait)
    try:
        return fn()
    except Exception as e:
        if is_rate_limit(e):
            pause_llm()
        raise