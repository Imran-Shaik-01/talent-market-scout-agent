"""One place to create the LLM (Gemini), plus safe retry and a fallback model."""
import os
import time

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

DEFAULT_MODEL = "gemini-2.5-flash"
DEFAULT_FALLBACK_MODEL = "gemini-3.5-flash-lite"  # separate quota from the main model
RATE_LIMIT_WAITS = (10, 20, 40)  # seconds to wait before each retry
PAUSE_SECONDS = 300  # skip the LLM after rate limiting for the rest of the run

_paused_until = 0.0  # time.monotonic() value; the LLM is skipped until then


class LLMUnavailable(Exception):
    """Raised at once while the LLM is paused, so every step uses its fallback."""


def get_llm(model: str | None = None) -> ChatGoogleGenerativeAI:
    """Return the Gemini chat model. Reads GOOGLE_API_KEY from .env.

    max_retries=0: the Google client otherwise waits silently for minutes on a
    rate limit. We handle waiting and fallback ourselves, so failures are fast.
    """
    return ChatGoogleGenerativeAI(
        model=model or os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
        max_retries=0,
        timeout=60,
    )


def model_names() -> list[str]:
    """Main model first, then the fallback model (if different)."""
    main = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
    backup = os.getenv("GEMINI_FALLBACK_MODEL", DEFAULT_FALLBACK_MODEL)
    return [main] if not backup or backup == main else [main, backup]


def is_rate_limit(error: Exception) -> bool:
    """True if the error looks like 'too many requests'."""
    text = f"{type(error).__name__} {error}".lower()
    return any(word in text for word in ("ratelimit", "429", "resource_exhausted", "quota"))


def is_model_unavailable(error: Exception) -> bool:
    """True if the model name is wrong or closed to this key (404 / not found)."""
    text = f"{type(error).__name__} {error}".lower()
    return "notfound" in text or "not_found" in text or "404" in text


def should_switch_model(error: Exception) -> bool:
    """True if trying the fallback model makes sense: rate limit, bad model, or timeout/overload."""
    text = f"{type(error).__name__} {error}".lower()
    busy = any(w in text for w in ("deadline", "504", "503", "unavailable", "timeout", "overloaded"))
    return is_rate_limit(error) or is_model_unavailable(error) or busy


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


def invoke_llm(prompt: str, schema=None, tools=None):
    """Call Gemini. On a rate limit, switch to the fallback model at once.

    Only the LAST model gets the slow wait-and-retry, so one busy model never
    stalls the run. Rate limits are counted per model, so the fallback usually works.
    """
    if is_paused():
        raise LLMUnavailable("LLM paused after a rate-limit error")

    def call(name: str):
        model = get_llm(name)
        if schema is not None:
            model = model.with_structured_output(schema)
        if tools:
            model = model.bind_tools(tools)
        return model.invoke(prompt)

    names = model_names()
    for name in names[:-1]:
        try:
            return call(name)
        except Exception as e:
            if not should_switch_model(e):
                raise
    return call_with_retry(lambda: call(names[-1]))
