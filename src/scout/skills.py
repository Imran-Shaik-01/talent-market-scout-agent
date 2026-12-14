"""Skill cleaning: merge spelling variants, count once per posting, keyword fallback."""
import re
from collections import Counter, defaultdict

# Canonical name -> lowercase variants that mean the same skill.
SKILL_ALIASES: dict[str, list[str]] = {
    "SQL": ["sql", "structured query language"],
    "PostgreSQL": ["postgresql", "postgres", "postgre sql"],
    "MySQL": ["mysql"],
    "SQL Server": ["sql server", "microsoft sql server", "ms sql server", "mssql", "t-sql", "tsql"],
    "Oracle": ["oracle", "oracle database", "oracle db"],
    "MongoDB": ["mongodb", "mongo db", "mongo"],
    "NoSQL": ["nosql", "no sql"],
    "Python": ["python", "python3", "python 3"],
    "R": ["r", "r programming", "r language"],
    "Java": ["java", "core java"],
    "JavaScript": ["javascript", "js", "java script", "ecmascript"],
    "TypeScript": ["typescript", "ts"],
    "C#": ["c#", "c sharp", "csharp"],
    "C++": ["c++", "cpp"],
    "Go": ["go", "golang"],
    "React": ["react", "reactjs", "react.js", "react js"],
    "Angular": ["angular", "angularjs", "angular.js"],
    "Node.js": ["node.js", "nodejs", "node js", "node"],
    ".NET": [".net", "dotnet", "dot net", ".net core", "asp.net"],
    "Spring Boot": ["spring boot", "springboot", "spring"],
    "Excel": ["excel", "ms excel", "microsoft excel", "advanced excel"],
    "Power BI": ["power bi", "powerbi", "microsoft power bi", "ms power bi"],
    "Tableau": ["tableau", "tableau desktop"],
    "Looker": ["looker", "looker studio", "google data studio"],
    "Data Analytics": ["analytics", "data analytics"],
    "Data Visualization": ["data visualization", "data visualisation", "data viz"],
    "ETL": ["etl", "elt", "etl/elt", "extract transform load"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "NLP": ["nlp", "natural language processing"],
    "Statistics": ["statistics", "statistical analysis", "statistical modeling", "statistical modelling"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Scikit-learn": ["scikit-learn", "scikit learn", "sklearn"],
    "TensorFlow": ["tensorflow", "tensor flow"],
    "PyTorch": ["pytorch", "torch"],
    "Spark": ["spark", "apache spark", "pyspark"],
    "Hadoop": ["hadoop"],
    "Kafka": ["kafka", "apache kafka"],
    "Airflow": ["airflow", "apache airflow"],
    "Snowflake": ["snowflake"],
    "Databricks": ["databricks"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure", "microsoft azure"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Terraform": ["terraform"],
    "Git": ["git"],
    "CI/CD": ["ci/cd", "cicd", "ci cd", "continuous integration"],
    "REST APIs": ["rest api", "rest apis", "restful api", "restful apis", "rest", "restful"],
    "Microservices": ["microservices", "microservice", "micro services"],
    "Linux": ["linux", "unix"],
    "Agile": ["agile", "scrum", "agile methodology", "agile methodologies"],
    "Jira": ["jira"],
    "Selenium": ["selenium"],
    "SAP": ["sap"],
    "Salesforce": ["salesforce"],
    "Communication": ["communication", "communication skills", "verbal communication", "written communication"],
    "Problem Solving": ["problem solving", "problem-solving"],
    "Analytical Skills": ["analytical skills", "analytical thinking"],
    "Leadership": ["leadership"],
    "Teamwork": ["teamwork", "team work", "team player", "collaboration"],
    "Project Management": ["project management"],
}

# Words that add nothing at the end of a skill ("SQL skills" -> "SQL").
SUFFIX_WORDS = {"skills", "skill", "knowledge", "experience", "proficiency", "expertise"}
GENERIC_SKILLS = {
    "ai",
    "artificial intelligence",
    "business intelligence",
    "data analytics",
    "search",
    "ibm technology",
}

# Too ambiguous to find in plain text (only matters for the keyword fallback).
AMBIGUOUS_ALIASES = {
    "r", "c", "go", "ai", "ml", "ts", "rest", "restful", "torch", "mongo", "collaboration",
}
# Everyday English words: the fallback accepts them only when capitalised ("Excel", not "excel").
CASE_SENSITIVE_ALIASES = {"excel", "spark", "node", "oracle", "spring"}

_ALIAS_TO_CANON: dict[str, str] = {}
for _canon, _aliases in SKILL_ALIASES.items():
    _ALIAS_TO_CANON[_canon.lower()] = _canon
    for _alias in _aliases:
        _ALIAS_TO_CANON[_alias] = _canon


def _clean_text(raw) -> str:
    """Tidy spaces and punctuation, and drop filler words at the end."""
    text = " ".join(str(raw or "").split())
    text = text.strip(" ,;:!?()[]{}\"'-").rstrip(".")
    words = text.split()
    while len(words) > 1 and words[-1].lower() in SUFFIX_WORDS:
        words.pop()
    return " ".join(words)


def clean_skill(raw) -> tuple[str, str] | None:
    """Return (key, display name), or None for junk.
    The key is the same for every spelling variant of one skill."""
    text = _clean_text(raw)
    key = text.lower()
    if not key or len(key) > 40 or len(key.split()) > 4 or not re.search(r"[a-z]", key):
        return None
    canon = _ALIAS_TO_CANON.get(key)
    if canon:
        if canon.lower() in GENERIC_SKILLS:
            return None
        return canon.lower(), canon
    if key in GENERIC_SKILLS:
        return None
    return key, text


def count_skills(per_posting: list[tuple[str, list[str]]], total: int, top_n: int = 15) -> list[dict]:
    """Count each skill ONCE per posting. per_posting = [(posting_id, [raw skills]), ...]."""
    counts: Counter = Counter()
    forms: dict[str, Counter] = defaultdict(Counter)
    examples: dict[str, list[str]] = defaultdict(list)

    for posting_id, raw_skills in per_posting:
        seen: set[str] = set()
        for raw in raw_skills or []:
            cleaned = clean_skill(raw)
            if not cleaned:
                continue
            key, display = cleaned
            if key in seen:  # the same skill twice in one posting counts once
                continue
            seen.add(key)
            counts[key] += 1
            forms[key][display] += 1
            if len(examples[key]) < 3:
                examples[key].append(posting_id)

    rows = []
    for key, n in counts.items():
        display = forms[key].most_common(1)[0][0]
        if display == display.lower():
            display = display.title()
        rows.append({
            "skill": display,
            "count": n,
            "share": round(n / total, 4) if total else 0.0,
            "example_ids": examples[key],
        })
    rows.sort(key=lambda r: (-r["count"], r["skill"].lower()))
    return rows[:top_n]


# ---------- keyword fallback (used only when the LLM fails or skips a posting) ----------
def _build_patterns() -> list[tuple[str, re.Pattern]]:
    patterns = []
    for canon, aliases in SKILL_ALIASES.items():
        insensitive, sensitive = [], []
        for alias in set(aliases) | {canon.lower()}:
            if alias in AMBIGUOUS_ALIASES:
                continue
            if alias in CASE_SENSITIVE_ALIASES:
                sensitive.append(re.escape(alias.capitalize()))
            else:
                insensitive.append(re.escape(alias))
        for words, flags in ((insensitive, re.IGNORECASE), (sensitive, 0)):
            if words:
                alt = "|".join(sorted(words, key=len, reverse=True))
                patterns.append(
                    (canon, re.compile(rf"(?<![A-Za-z0-9])(?:{alt})(?![A-Za-z0-9])", flags))
                )
    return patterns


_FALLBACK_PATTERNS = _build_patterns()


def keyword_skills(text: str) -> list[str]:
    """Find known skills in plain text. Less smart than the LLM, but it never fails."""
    found: list[str] = []
    for canon, pattern in _FALLBACK_PATTERNS:
        if canon not in found and pattern.search(text or ""):
            found.append(canon)
    return found