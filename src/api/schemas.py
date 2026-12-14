"""Request bodies for the API. Pydantic checks them before the agent runs."""
from typing import Annotated, Optional

from pydantic import BaseModel, Field, StringConstraints

Role = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Tiny = Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)]
Answer = Annotated[str, StringConstraints(max_length=500)]


class StartRequest(BaseModel):
    """What the user types into the form."""

    role: Role
    location: ShortText = ""
    seniority: Optional[Tiny] = None
    work_mode: Optional[Tiny] = None
    currency: Optional[Tiny] = None
    require_plan_approval: bool = False


class ResumeRequest(BaseModel):
    """The user's reply to a pause."""

    answers: Optional[list[Answer]] = Field(default=None, max_length=3)
    plan_edits: Optional[dict] = None
