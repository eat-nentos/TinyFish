from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

Mode = Literal["discover", "target", "hybrid"]
SourceType = Literal["official_site", "employer_ats", "job_platform"]
Status = Literal["open", "closed", "unverified"]

NOT_STATED = "not stated"


class Profile(BaseModel):
    """Stage 1: typed request object."""
    mode: Mode = "hybrid"
    skills: list[str]
    roles: list[str] = Field(default_factory=list)
    degree: str = ""
    grad_year: Optional[int] = None
    target_companies: list[str] = Field(default_factory=list)  # names or career URLs
    location: str = ""
    work_mode: str = ""  # "", "remote", "hybrid", "on-site"
    min_duration_months: Optional[int] = None
    min_stipend_inr: Optional[int] = None
    domains: list[str] = Field(default_factory=list)
    resume_text: str = ""

    def validate_for_mode(self) -> None:
        if not self.skills:
            raise ValueError("At least one skill is required.")
        if self.mode in ("target", "hybrid") and not self.target_companies:
            if self.mode == "target":
                raise ValueError("'My target companies' mode needs at least one company or URL.")


class Candidate(BaseModel):
    """Stage 2 output: a discovered link. A snippet is NOT evidence."""
    url: str
    title: str = ""
    snippet: str = ""
    source_type: SourceType
    domain: str
    found_via: str = ""


class Listing(BaseModel):
    """Stages 3-6 output. Mirrors the bounty output schema."""
    search_mode: Mode
    company: str = NOT_STATED
    role_title: str = NOT_STATED
    source_type: SourceType
    source_url: str
    location: str = NOT_STATED
    work_mode: str = NOT_STATED
    duration: str = NOT_STATED
    stipend: str = NOT_STATED
    eligibility: str = NOT_STATED
    skills_required: list[str] = Field(default_factory=list)
    deadline: str = NOT_STATED  # ISO date | rolling | not stated
    apply_url: str = ""
    preferred_source: str = ""
    all_source_urls: list[str] = Field(default_factory=list)
    retrieved_at: str = ""
    match_score: int = 0
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    match_rationale: str = ""
    status: Status = "unverified"
    confidence: float = 0.0
    verification_note: str = ""


class SearchResult(BaseModel):
    listings: list[Listing]
    coverage: dict[str, int]
    failures: list[dict]
    api_stats: dict[str, int]
    retrieved_at: str
