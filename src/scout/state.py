"""Typed state for the Talent Market Scout graph."""
import operator
from typing import Annotated, Literal, Optional, TypedDict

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
    title_variants: list[str] = Field(
        default_factory=list,
        description="2 to 4 job titles employers really use for this role. Most common first.",
    )
    location: str = Field(default="", description="City, state or region to search.")
    country: str = Field(default="us", description="2-letter Adzuna country code, e.g. us, in, gb.")
    max_days_old: int = Field(default=30, description="Only postings from the last N days.")
    target_postings: int = Field(default=100, description="How many postings we would like in total.")


class ClarityCheck(BaseModel):
    """The LLM's answer to: is this hiring request clear enough to search?"""
    is_clear: bool = Field(description="True if we can search a job board without guessing.")
    questions: list[str] = Field(
        default_factory=list,
        description="1 to 3 short questions. Empty if the request is clear.",
    )
    role: Optional[str] = Field(
        default=None,
        description="Role rewritten using the user's answers, e.g. 'Software Engineer'.",
    )
    location: Optional[str] = Field(
        default=None,
        description="Location rewritten using the user's answers, e.g. 'Dallas, Texas'.",
    )
    reason: str = ""


class PostingSkills(BaseModel):
    """Skills found in ONE posting."""
    index: int = Field(description="The number in square brackets in front of the posting.")
    skills: list[str] = Field(
        default_factory=list,
        description="Skills, tools, technologies or certifications the posting asks for. 1 to 4 words each.",
    )


class BatchSkills(BaseModel):
    """Skills for every posting in one batch."""
    postings: list[PostingSkills] = Field(default_factory=list)


class BatchInput(TypedDict):
    """What one parallel batch worker receives (sent with Send)."""
    batch_id: int
    role: str
    postings: list[dict]

# ---------- Phase 5: the market brief ----------
Confidence = Literal["High", "Medium", "Low"]
OutlookLabel = Literal["Favourable", "Competitive", "Hard to fill"]


class PostingEvidence(BaseModel):
    """A small, directly inspectable sample of the postings behind an insight."""
    id: str
    title: str
    company: Optional[str] = None
    url: Optional[str] = None


class Insight(BaseModel):
    """One finding, with how sure we are and how many postings are behind it."""
    text: str
    confidence: Confidence
    evidence_count: int = Field(ge=0, description="Number of postings behind this finding.")
    evidence: list[PostingEvidence] = Field(default_factory=list)


class SalaryBand(BaseModel):
    """Suggested pay for the job ad. All numbers come from postings that disclose pay."""
    low: Optional[int] = None       # 25th percentile
    median: Optional[int] = None
    high: Optional[int] = None      # 75th percentile
    currency: str = "USD"
    period: str = "annual"
    based_on_postings: int = 0
    note: str = ""


class SkillRecommendation(BaseModel):
    skill: str
    postings: int
    share: float


class Recommendations(BaseModel):
    job_title: str
    title_reason: str = ""
    salary_band: SalaryBand
    top_skills: list[SkillRecommendation] = Field(default_factory=list)


class HiringOutlook(BaseModel):
    label: OutlookLabel
    reason: str


class RunNotes(BaseModel):
    questions_and_answers: list[str] = Field(default_factory=list)
    postings_analysed: int = 0
    assumptions: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class MarketBrief(BaseModel):
    """The final answer. Saved as JSON and also rendered as Markdown."""
    role: str
    location: str
    summary: str
    data_warning: Optional[str] = None
    model_warning: Optional[str] = None
    insights: list[Insight] = Field(default_factory=list)
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    run_notes: RunNotes


class BriefDraft(BaseModel):
    """The only two things the LLM writes. All numbers are computed in Python."""
    summary: str = Field(
        description="2 to 3 sentences about the market. Use only numbers from the FACTS."
    )
    job_title: str = Field(
        description="ONE job title copied exactly from the candidate list."
    )


class AgentState(TypedDict, total=False):
    # Step 1: intake
    role: str
    location: str
    seniority: Optional[str]
    work_mode: Optional[str]      # remote / on-site / hybrid
    currency: Optional[str]
    require_plan_approval: bool   # True = pause so the user can approve the search plan

    # Step 2: clarify (human-in-the-loop)
    needs_clarification: bool
    clarifying_questions: list[str]                 # questions of the latest round
    clarifying_answers: list[str]                   # answers of the latest round
    qa_history: Annotated[list[str], operator.add]  # every "Q | A" so far (appends)
    clarify_rounds: int                             # how many times we paused

    # Step 3: plan and fetch
    search_plan: dict                               # a SearchPlan as a dict
    postings: list[dict]                            # deduped, relevant postings (replaced each fetch)
    retry_count: int                                # broaden retries used (max 2)
    fetch_errors: Annotated[list[str], operator.add]
    fetch_failed: bool                              # True if every API call failed
    variant_totals: dict                            # title -> total jobs Adzuna says exist

    # Step 4: analysis
    batch_results: Annotated[list[dict], operator.add]  # one entry per batch worker
    analysis: dict

    # Step 5: output
    brief: dict
    brief_markdown: str
    run_notes: Annotated[list[str], operator.add]