from src.scout.tools.adzuna import search_jobs

result = search_jobs.invoke({"what": "data analyst", "where": "Bangalore", "country": "in"})
print("Error:", result["error"])
print("Total in market:", result["total_count"])
print("Fetched:", len(result["postings"]))
for p in result["postings"][:3]:
    print("-", p["title"], "|", p["company"], "|", p["salary_min"], p["salary_max"])