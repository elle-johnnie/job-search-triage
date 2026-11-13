"""Core data types shared across the pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class Category(StrEnum):
    """What kind of job search email this is. The eval harness measures accuracy per category."""

    JOB_ALERT = "job_alert"  # LinkedIn/Indeed alerts and recommendations
    APPLICATION_CONFIRMATION = "application_confirmation"  # "Thanks for applying"
    REJECTION = "rejection"  # "We've decided to move forward with other candidates"
    MOVED_FORWARD = "moved_forward"  # Advances to a new stage: interview or assessment invite
    RECRUITER_OUTREACH = "recruiter_outreach"  # A human reaching out first
    OTHER = "other"  # Newsletters, webinars, anything not actionable
    # Logistics for a stage already offered: times, confirmations, reschedules, reminders
    INTERVIEW_SCHEDULING = "interview_scheduling"


@dataclass(frozen=True)
class EmailMessage:
    id: str
    thread_id: str
    sender: str
    subject: str
    date: datetime
    snippet: str
    body: str


@dataclass
class JobListing:
    """One role extracted from a job alert email. An alert can contain several."""

    company: str
    title: str
    location: str | None = None
    remote: bool | None = None
    salary: str | None = None
    url: str | None = None


@dataclass
class Classification:
    message_id: str
    classifier: str  # "baseline" or "llm", so you can compare them in evals
    category: Category
    company: str | None = None
    title: str | None = None
    req_id: str | None = None
    listings: list[JobListing] = field(default_factory=list)
