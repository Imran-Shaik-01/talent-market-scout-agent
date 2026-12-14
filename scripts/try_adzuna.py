"""Manual Adzuna check.

Run from the project root:
    python -m scripts.try_adzuna
"""
from src.scout.tools.adzuna import search_jobs


def main() -> None:
    result = search_jobs.invoke({
        "what": "data analyst",
        "where": "Bangalore",
        "country": "in",
    })
    print("Error:", result["error"])
    print("Total in market:", result["total_count"])
    print("Fetched:", len(result["postings"]))
    for posting in result["postings"][:3]:
        print(
            "-", posting["title"], "|", posting["company"], "|",
            posting["salary_min"], posting["salary_max"],
        )


if __name__ == "__main__":
    main()
