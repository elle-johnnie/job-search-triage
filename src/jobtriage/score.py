"""Rank job listings against fit_profile.yaml.

This is the other interesting part, and it's yours. The skeleton below loads the
profile and wires scores into the database; the scoring logic is a placeholder.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

import yaml

from .dedup import normalize_title


@dataclass
class ScoredListing:
    key: str
    company: str
    title: str
    score: float
    reasons: list[str]
    url: str | None = None
    salary: str | None = None


def load_profile(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def score_listing(company: str, title: str, location: str | None, remote: bool | None,
                  profile: dict) -> tuple[float, list[str]]:
    """Return (score, human-readable reasons). Negative infinity means "drop it".

    TODO(LJ): Replace this placeholder. Things to decide:
      - Hard filters vs soft penalties (is a Senior role a drop or a -2?)
      - How to treat remote=None (unknown) vs remote=False
      - Whether domain keywords match on title only, or need the job description
        (alert emails rarely include it; you may want to fetch the posting)
      - Aggregators: flag, penalize, or resolve to the real employer?
    Write tests in tests/test_score.py for each rule as you add it.
    """
    title_norm = normalize_title(title)
    words = set(title_norm.split())
    if words & set(profile["level"]["exclude"]):
        return float("-inf"), ["excluded level"]

    score, reasons = 0.0, []
    for domain in profile["domains"]["strong"]:
        if domain in title_norm:
            score += 2
            reasons.append(f"domain: {domain}")
    if words & set(profile["level"]["stretch"]):
        score -= 1
        reasons.append("stretch level")
    return score, reasons


def rank_unapplied(conn: sqlite3.Connection, profile: dict, since_iso: str,
                   limit: int = 5) -> list[ScoredListing]:
    applied = {row["key"] for row in conn.execute("SELECT key FROM applications")}
    rows = conn.execute("SELECT * FROM listings WHERE last_seen >= ?", (since_iso,))
    scored = []
    for row in rows:
        if row["key"] in applied:
            continue
        remote = None if row["remote"] is None else bool(row["remote"])
        score, reasons = score_listing(row["company"], row["title"], row["location"],
                                       remote, profile)
        conn.execute("UPDATE listings SET score = ? WHERE key = ?",
                     (None if score == float("-inf") else score, row["key"]))
        if score != float("-inf"):
            scored.append(ScoredListing(row["key"], row["company"], row["title"], score,
                                        reasons, row["url"], row["salary"]))
    scored.sort(key=lambda s: s.score, reverse=True)
    return scored[:limit]
