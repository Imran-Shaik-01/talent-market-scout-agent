"""Print Gemini model names available to the API key in .env.

Run from the project root:
    python -m scripts.list_models
"""
import os

from dotenv import load_dotenv
from google import genai


def main() -> None:
    load_dotenv()
    client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    for model in client.models.list():
        if "gemini" in model.name:
            print(model.name)


if __name__ == "__main__":
    main()
