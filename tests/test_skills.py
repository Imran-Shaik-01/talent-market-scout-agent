from src.scout.skills import clean_skill, count_skills, keyword_skills


def test_variants_merge_to_one_skill():
    assert clean_skill("Postgres")[0] == clean_skill("PostgreSQL")[0]
    assert clean_skill("Postgres")[1] == "PostgreSQL"
    assert clean_skill("MS Excel")[1] == "Excel"
    assert clean_skill("Microsoft Excel")[1] == "Excel"
    assert clean_skill("PowerBI")[1] == "Power BI"
    assert clean_skill("SQL skills")[1] == "SQL"
    assert clean_skill("ReactJS")[1] == "React"


def test_unknown_skill_keeps_clean_name():
    assert clean_skill("data modeling skills") == ("data modeling", "data modeling")


def test_junk_is_rejected():
    assert clean_skill("") is None
    assert clean_skill("x" * 50) is None
    assert clean_skill("five years of hands on experience") is None
    assert clean_skill("2024") is None


def test_generic_category_terms_do_not_count_as_skills():
    assert clean_skill("AI") is None
    assert clean_skill("Artificial Intelligence") is None
    assert clean_skill("Business Intelligence") is None
    assert clean_skill("Analytics") is None
    assert clean_skill("Data Analytics") is None


def test_count_once_per_posting_and_merge_variants():
    per_posting = [
        ("1", ["SQL", "sql", "SQL skills"]),  # SQL three times in one posting counts once
        ("2", ["Postgres"]),
        ("3", ["PostgreSQL", "Excel"]),
    ]
    rows = count_skills(per_posting, total=3)
    assert [r["skill"] for r in rows] == ["PostgreSQL", "Excel", "SQL"]
    assert rows[0]["count"] == 2 and rows[0]["share"] == 0.6667
    assert rows[0]["example_ids"] == ["2", "3"]
    assert rows[2]["count"] == 1


def test_count_respects_top_n():
    per_posting = [("1", ["SQL", "Excel", "Python"])]
    assert len(count_skills(per_posting, total=1, top_n=2)) == 2


def test_keyword_fallback_finds_known_skills():
    text = "Need SQL, Python and MS Excel. Power BI preferred. Experience with Postgres."
    assert set(keyword_skills(text)) >= {"SQL", "Python", "Excel", "Power BI", "PostgreSQL"}


def test_keyword_fallback_ignores_common_words():
    text = "Go-getters who excel in a fast spring season. The rest is up to you."
    assert keyword_skills(text) == []


def test_keyword_fallback_symbols():
    assert set(keyword_skills("C# and C++ developer")) == {"C#", "C++"}