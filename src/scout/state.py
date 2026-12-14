"""Typed state for the Talent Market Scout graph."""
from typing import Optional, TypedDict
from pydantic import BaseModel, Field


class JobPosting(BaseModel):
    """One cleaned job posting, the same shape no matter the API."""
    id: str
    title: str
    company: Optional[str] = None
    location: Optional[str] = None
    description: str = ""
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_is_predicted: bool = False
    currency: Optional[str] = None
    contract_time: Optional[str] = None
    created: Optional[str] = None
    url: Optional[str] = None


class SearchPlan(BaseModel):
    """What the agent decided to search for."""
    title_variants: list[str] = Field(default_factory=list)
    location: str = ""
    country: str = "us"
    max_days_old: int = 30
    target_postings: int = 100


class AgentState(TypedDict, total=False):
    # Step 1: intake
    role: str
    location: str
    seniority: Optional[str]
    work_mode: Optional[str]      # remote / on-site / hybrid
    currency: Optional[str]

    # Step 2: clarify (human-in-the-loop)
    needs_clarification: bool
    clarifying_questions: list[str]
    clarifying_answers: list[str]

    # Step 3: plan and fetch
    search_plan: dict
    postings: list[dict]
    retry_count: int
    fetch_errors: list[str]

    # Step 4: analysis
    analysis: dict

    # Step 5: output
    brief: dict
    brief_markdown: str
    run_notes: list[str]