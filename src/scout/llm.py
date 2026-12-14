"""One place to create the LLM (Gemini), plus a safe retry for rate limits."""
import os
import time

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

DEFAULT_MODEL = "gemini-2.5-flash"
RATE_LIMIT_WAITS = (10, 20, 40)  # seconds to wait before each retry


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


def call_with_retry(fn):
    """Run fn(). On a rate-limit error, wait and try again. Other errors are raised at once."""
    for wait in RATE_LIMIT_WAITS:
        try:
            return fn()
        except Exception as e:
            if not is_rate_limit(e):
                raise
            time.sleep(wait)
    return fn()