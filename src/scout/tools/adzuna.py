"""Adzuna jobs API exposed as a LangChain tool."""
import os
import time
from typing import Optional

import requests
from dotenv import load_dotenv
from langchain_core.tools import tool

from src.scout.state import JobPosting

load_dotenv()

BASE_URL = "https://api.adzuna.com/v1/api/jobs"
SUPPORTED_COUNTRIES = {
    "gb", "us", "in", "au", "ca", "de", "fr", "nl", "nz", "pl",
    "sg", "za", "br", "at", "ch", "it", "mx", "es",
}
CURRENCY_BY_COUNTRY = {
    "us": "USD", "in": "INR", "gb": "GBP", "au": "AUD", "ca": "CAD",
    "sg": "SGD", "de": "EUR", "fr": "EUR", "nl": "EUR", "nz": "NZD",
    "at": "EUR", "it": "EUR", "es": "EUR", "pl": "PLN", "br": "BRL",
    "ch": "CHF", "mx": "MXN", "za": "ZAR",
}


def _clean(raw: dict, country: str) -> JobPosting:
    return JobPosting(
        id=str(raw.get("id")),
        title=raw.get("title", "") or "",
        company=(raw.get("company") or {}).get("display_name"),
        location=(raw.get("location") or {}).get("display_name"),
        description=raw.get("description", "") or "",
        salary_min=raw.get("salary_min"),
        salary_max=raw.get("salary_max"),
        salary_is_predicted=str(raw.get("salary_is_predicted", "0")) == "1",
        currency=CURRENCY_BY_COUNTRY.get(country),
        contract_time=raw.get("contract_time"),
        created=raw.get("created"),
        url=raw.get("redirect_url"),
    )


@tool
def search_jobs(
    what: str,
    where: str,
    country: str = "us",
    max_days_old: int = 30,
    page: int = 1,
    results_per_page: int = 50,
) -> dict:
    """Search real job postings from the Adzuna API.

    Args:
        what: Job title or keywords, e.g. "data analyst".
        where: City, state or region, e.g. "Bangalore".
        country: 2-letter Adzuna country code (us, in, gb, au, ca...).
        max_days_old: Only return jobs posted in the last N days.
        page: Page number, starting at 1.
        results_per_page: How many jobs per page (max 50).

    Returns a dict with: postings (list), total_count (int), error (str or None).
    """
    country = country.lower()
    if country not in SUPPORTED_COUNTRIES:
        return {"postings": [], "total_count": 0,
                "error": f"Unsupported country code: {country}"}

    app_id, app_key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
    if not app_id or not app_key:
        return {"postings": [], "total_count": 0,
                "error": "Missing ADZUNA_APP_ID or ADZUNA_APP_KEY in .env"}

    params = {
        "app_id": app_id,
        "app_key": app_key,
        "what": what,
        "max_days_old": max_days_old,
        "results_per_page": min(results_per_page, 50),
        "content-type": "application/json",
    }
    if where and where.strip():
        params["where"] = where.strip()
    url = f"{BASE_URL}/{country}/search/{page}"

    last_error: Optional[str] = None
    for attempt in range(3):  # retry on rate limit, timeout, server error
        try:
            resp = requests.get(url, params=params, timeout=15)
            if resp.status_code == 429 or resp.status_code >= 500:
                last_error = f"HTTP {resp.status_code}"
                time.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            data = resp.json()
            postings = [_clean(r, country).model_dump() for r in data.get("results", [])]
            return {"postings": postings,
                    "total_count": data.get("count", 0),
                    "error": None}
        except requests.Timeout:
            last_error = "Request timed out"
            time.sleep(2 ** attempt)
        except requests.RequestException as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            status_note = f" (HTTP {status})" if status else ""
            return {
                "postings": [],
                "total_count": 0,
                "error": f"API error: {type(e).__name__}{status_note}",
            }
    return {"postings": [], "total_count": 0, "error": f"Failed after retries: {last_error}"}