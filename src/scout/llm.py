"""One place to create the LLM (Gemini)."""
import os

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

DEFAULT_MODEL = "gemini-2.5-flash"


def get_llm(temperature: float = 0.0) -> ChatGoogleGenerativeAI:
    """Return the Gemini chat model. Reads GOOGLE_API_KEY from .env."""
    return ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
        temperature=temperature,
        max_retries=2,
    )