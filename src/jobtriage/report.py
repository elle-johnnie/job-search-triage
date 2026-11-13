"""Markdown renderers for the daily digest and the weekly ESD tally."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .score import rank_unapplied

PACIFIC = ZoneInfo("America/Los_Angeles")
REQUIRED_WEEKLY_ACTIVITIES = 3


def week_bounds(now: datetime) -> tuple[datetime, datetime]:
    """Sunday 00:00 through Saturday 23:59:59 Pacific, the week containing `now`."""
    local = now.astimezone(PACIFIC)
    start = (local - timedelta(days=(local.weekday() + 1) % 7)).replace(
        hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=7) - timedelta(seconds=1)


def _messages_by_category(conn: sqlite3.Connection, classifier: str, categories: list[str],
                          since_iso: str) -> list[sqlite3.Row]:
    marks = ",".join("?" for _ in categories)
    return list(conn.execute(
        f"""SELECT m.id, m.sender, m.subject, m.date, c.category, c.company, c.title
            FROM messages m JOIN classifications c ON c.message_id = m.id
            WHERE c.classifier = ? AND c.category IN ({marks}) AND m.date >= ?
            ORDER BY m.date""",
        (classifier, *categories, since_iso),
    ))


def _interview_activities(conn: sqlite3.Connection, classifier: str, start: datetime,
                          end: datetime) -> list[sqlite3.Row]:
    """One interview activity per employer per week.

    An interview process sends an invite plus several scheduling emails; counting each
    one would inflate the ESD tally. Employers without an extracted company name are
    keyed by sender instead.
    """
    rows = _messages_by_category(conn, classifier, ["moved_forward", "interview_scheduling"],
                                 start.isoformat())
    seen, activities = set(), []
    for r in rows:
        if datetime.fromisoformat(r["date"]) > end:
            continue
        key = (r["company"] or r["sender"]).strip().lower()
        if key not in seen:
            seen.add(key)
            activities.append(r)
    return activities


def render_digest(conn: sqlite3.Connection, classifier: str, profile: dict,
                  since: datetime) -> str:
    since_iso = since.isoformat()
    lines = [f"# Job digest ({datetime.now(PACIFIC):%a %b %d})", ""]

    actions = _messages_by_category(
        conn, classifier, ["moved_forward", "interview_scheduling", "recruiter_outreach"],
        since_iso)
    lines.append("## Action needed")
    lines += [f"- **{r['company'] or r['sender']}**: {r['subject']}" for r in actions] or [
        "- Nothing needs a reply today"]

    updates = _messages_by_category(
        conn, classifier, ["application_confirmation", "rejection"], since_iso)
    lines += ["", "## Application updates"]
    lines += [f"- {r['category'].replace('_', ' ')}: {r['company'] or '?'}, {r['title'] or '?'}"
              for r in updates] or ["- None"]

    picks = rank_unapplied(conn, profile, since_iso)
    lines += ["", "## Top picks"]
    for p in picks:
        extras = ", ".join(x for x in [p.salary, "; ".join(p.reasons)] if x)
        link = f" ([link]({p.url}))" if p.url else ""
        lines.append(f"- **{p.company}**, {p.title}{link}" + (f": {extras}" if extras else ""))
    if not picks:
        lines.append("- No new matches")
    conn.commit()
    return "\n".join(lines) + "\n"


def render_tally(conn: sqlite3.Connection, classifier: str, now: datetime) -> str:
    start, end = week_bounds(now)
    rows = list(conn.execute(
        """SELECT company, title, req_id, applied_on FROM applications
           WHERE applied_on >= ? AND applied_on <= ? ORDER BY applied_on""",
        (start.isoformat(), end.isoformat()),
    ))
    interviews = _interview_activities(conn, classifier, start, end)

    count = len(rows) + len(interviews)
    remaining = max(0, REQUIRED_WEEKLY_ACTIVITIES - count)
    lines = [
        f"# {count} of {REQUIRED_WEEKLY_ACTIVITIES} activities, week ending {end:%m/%d/%Y}",
        "",
        f"**{remaining} more needed by Saturday night.**" if remaining else "Requirement met.",
        "",
        "| Date | Employer | Job title / ref | How | Type | Employer contact |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        date = datetime.fromisoformat(r["applied_on"]).astimezone(PACIFIC)
        ref = r["title"] + (f" ({r['req_id']})" if r["req_id"] else "")
        # TODO(LJ): Pull the careers URL or recruiter email from the message body so
        # this column stops saying MISSING. ESD requires it.
        lines.append(f"| {date:%m/%d/%Y} | {r['company']} | {ref} | Online | "
                     f"Application/resume | MISSING |")
    for r in interviews:
        date = datetime.fromisoformat(r["date"]).astimezone(PACIFIC)
        lines.append(f"| {date:%m/%d/%Y} | {r['company'] or 'MISSING'} | "
                     f"{r['title'] or 'MISSING'} | Email | Interview | {r['sender']} |")
    lines += ["", ("_Applications without an email confirmation won't appear here; "
                   "add those to your log by hand._")]
    return "\n".join(lines) + "\n"
