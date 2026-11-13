"""LLM classifier using the Claude API with a forced tool call for structured output.

This is one of the interesting parts. The plumbing works; the prompt is a first
draft. Iterate on SYSTEM_PROMPT against your eval set and keep notes on what
changed and why (that history makes a great interview story).
"""

from __future__ import annotations

import os

from ..models import Category, Classification, EmailMessage, JobListing

# TODO(LJ): Iterate on this prompt using `jobtriage eval --classifier llm`.
# Ideas to try, one at a time, measuring each:
#   - Few-shot examples of the confusing cases (rejections that open with "thank you")
#   - Telling it about aggregators that repost other companies' jobs
#   - Asking for a short rationale field before the category (often helps accuracy)
SYSTEM_PROMPT = """You classify emails from a software engineer's job search inbox.

Categories:
- job_alert: automated job recommendations or alerts listing one or more open roles
- application_confirmation: an employer confirming it received an application
- rejection: an employer declining the candidate
- moved_forward: the candidate advances to a new stage, such as an invitation to a
  recruiter call, phone screen, interview, or technical assessment/screening (OA)
- interview_scheduling: logistics for a stage already offered, such as proposed times,
  booking links, calendar invites, confirmations, reschedules, and reminders
- recruiter_outreach: a person reaching out first about a role or requesting a resume specifically
- other: anything else (newsletters, webinars, marketing)

moved_forward vs interview_scheduling: If the email moves the candidate to a new stage,
it is moved_forward, even when it also includes a booking link. If it is part of an email thread,
or a reply that confirms, arranges, or rearranges the time for a stage already offered, it is 
interview_scheduling.

application_confirmation vs rejection: A rejection email may be politely worded and convey both gratitude 
for applying and regret about closing the role, filling the role, or moving forward with other candidates

Examples of application_confirmation vs rejection:
- Subject: Your application to Blob4U
  Body: Thank you for applying ... we've decided to move forward with other candidates.
  → rejection

- Subject: Update on Software Engineer (R-4821)
  Body: Thanks for your interest in Globex! This position has been filled.
  We'll keep your resume on file for future openings.
  → rejection

- Subject: We received your application
  Body: Thank you for applying to SpaceFace. Our team will review your
  application and reach out if there's a match.
  → application_confirmation



Extract the employer and job title when the email is about a specific application.
For job_alert, list every role in the email. Use null for anything not stated.
Never guess a company or title that is not in the email."""

TOOL = {
    "name": "record_classification",
    "description": "Record the classification of one email.",
    "input_schema": {
        "type": "object",
        "properties": {
            "category": {"type": "string", "enum": [c.value for c in Category]},
            "company": {"type": ["string", "null"]},
            "title": {"type": ["string", "null"]},
            "req_id": {
                "type": ["string", "null"],
                "description": "Requisition or job reference ID, if shown",
            },
            "listings": {
                "type": "array",
                "description": "Roles listed in a job alert. Empty for other categories.",
                "items": {
                    "type": "object",
                    "properties": {
                        "company": {"type": "string"},
                        "title": {"type": "string"},
                        "location": {"type": ["string", "null"]},
                        "remote": {"type": ["boolean", "null"]},
                        "salary": {"type": ["string", "null"]},
                        "url": {"type": ["string", "null"]},
                    },
                    "required": ["company", "title"],
                },
            },
        },
        "required": ["category", "listings"],
    },
}

MAX_BODY_CHARS = 12_000  # Alert emails are long; this keeps cost predictable.


class LLMClassifier:
    name = "llm"

    def __init__(self, model: str | None = None):
        import anthropic

        self.client = anthropic.Anthropic()
        self.model = model or os.environ.get("JOBTRIAGE_MODEL", "claude-haiku-5-5")

    def classify(self, msg: EmailMessage) -> Classification:
        content = (
            f"From: {msg.sender}\nSubject: {msg.subject}\nDate: {msg.date:%Y-%m-%d}\n\n"
            f"{msg.body[:MAX_BODY_CHARS] or msg.snippet}"
        )
        response = self.client.messages.create(
            model=self.model,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            tools=[TOOL],
            tool_choice={"type": "tool", "name": TOOL["name"]},
            messages=[{"role": "user", "content": content}],
        )
        data = next(block.input for block in response.content if block.type == "tool_use")
        return Classification(
            message_id=msg.id,
            classifier=self.name,
            category=Category(data["category"]),
            company=data.get("company"),
            title=data.get("title"),
            req_id=data.get("req_id"),
            listings=[JobListing(**listing) for listing in data.get("listings", [])],
        )
