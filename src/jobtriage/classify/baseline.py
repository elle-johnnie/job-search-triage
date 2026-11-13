"""Rule-based baseline classifier.

This exists so the LLM classifier has something to beat. In an interview,
"the LLM improved rejection recall from X to Y over a keyword baseline" is a far
stronger claim than "I used an LLM." Keep this dumb on purpose.
"""

from __future__ import annotations

import re

from ..models import Category, Classification, EmailMessage, JobListing

ALERT_SENDERS = ("jobalerts-noreply@linkedin.com", "jobs-noreply@linkedin.com",
                 "match.indeed.com")
REJECTION = re.compile(
    r"move forward with other candidates|decided not to (?:move|proceed)|"
    r"not (?:be )?moving forward|unfortunately|no longer under consideration",
    re.IGNORECASE,
)
CONFIRMATION = re.compile(
    r"thank(?:s| you) for (?:applying|your application)|application (?:has been )?received|"
    r"we(?:'|’)ve received your application|application was sent",
    re.IGNORECASE,
)
# Strong signals of a new stage; checked before scheduling so an invite that also
# carries a booking link still counts as moving forward.
STAGE_ADVANCE = re.compile(
    r"assessment|coding challenge|hackerrank|codesignal|invite you|"
    r"next (?:step|round|stage)",
    re.IGNORECASE,
)
SCHEDULING = re.compile(
    r"reschedul|calendly|goodtime|availability|time slots?|calendar invit|"
    r"^invitation:|(?:interview|call) (?:is )?confirmed|confirm(?:ing)? your",
    re.IGNORECASE | re.MULTILINE,
)
MOVED_FORWARD = re.compile(r"schedule (?:a|an|your)|interview", re.IGNORECASE)
NO_REPLY = re.compile(r"no-?reply|donotreply|notifications?@", re.IGNORECASE)

# "Software Engineer II at Indeed" (LinkedIn) / "Software Engineer II @ Indeed" (Indeed)
SUBJECT_ROLE = re.compile(r"^(?P<title>.+?)\s+(?:at|@)\s+(?P<company>[^:]+?)(?::.*)?$")


class BaselineClassifier:
    name = "baseline"

    def classify(self, msg: EmailMessage) -> Classification:
        text = f"{msg.subject}\n{msg.snippet}\n{msg.body[:3000]}"
        sender = msg.sender.lower()

        if any(s in sender for s in ALERT_SENDERS):
            listings = []
            if m := SUBJECT_ROLE.match(msg.subject):
                listings.append(JobListing(company=m["company"].strip(),
                                           title=m["title"].strip()))
            return Classification(msg.id, self.name, Category.JOB_ALERT, listings=listings)

        # Order matters: rejections often also say "thank you for applying".
        if REJECTION.search(text):
            category = Category.REJECTION
        elif CONFIRMATION.search(text):
            category = Category.APPLICATION_CONFIRMATION
        elif STAGE_ADVANCE.search(text):
            category = Category.MOVED_FORWARD
        elif SCHEDULING.search(text):
            category = Category.INTERVIEW_SCHEDULING
        elif MOVED_FORWARD.search(text):
            category = Category.MOVED_FORWARD
        elif not NO_REPLY.search(sender):
            category = Category.RECRUITER_OUTREACH
        else:
            category = Category.OTHER
        return Classification(msg.id, self.name, category)
