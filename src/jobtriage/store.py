"""SQLite store.

Design note: Gmail is the real source of truth. Every write here is idempotent and
keyed by Gmail message id, so if the database is lost (CI cache eviction, a bad
migration) you can rebuild it by re-running ingest with a longer --days window.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from .dedup import listing_key
from .models import Category, Classification, EmailMessage, JobListing

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id          TEXT PRIMARY KEY,
    thread_id   TEXT NOT NULL,
    sender      TEXT NOT NULL,
    subject     TEXT NOT NULL,
    date        TEXT NOT NULL,
    snippet     TEXT NOT NULL,
    body        TEXT NOT NULL,
    fetched_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS classifications (
    message_id  TEXT NOT NULL REFERENCES messages(id),
    classifier  TEXT NOT NULL,
    category    TEXT NOT NULL,
    company     TEXT,
    title       TEXT,
    req_id      TEXT,
    listings    TEXT NOT NULL DEFAULT '[]',
    created_at  TEXT NOT NULL,
    PRIMARY KEY (message_id, classifier)
);

-- One row per distinct role seen in alerts, deduped by normalized company|title.
CREATE TABLE IF NOT EXISTS listings (
    key         TEXT PRIMARY KEY,
    company     TEXT NOT NULL,
    title       TEXT NOT NULL,
    location    TEXT,
    remote      INTEGER,
    salary      TEXT,
    url         TEXT,
    score       REAL,
    first_seen  TEXT NOT NULL,
    last_seen   TEXT NOT NULL,
    times_seen  INTEGER NOT NULL DEFAULT 1
);

-- One row per application, keyed the same way so alerts can be cross-checked.
CREATE TABLE IF NOT EXISTS applications (
    key             TEXT PRIMARY KEY,
    company         TEXT NOT NULL,
    title           TEXT NOT NULL,
    req_id          TEXT,
    status          TEXT NOT NULL,
    applied_on      TEXT,
    updated_on      TEXT NOT NULL,
    last_message_id TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_date ON messages(date);
"""

# Later-stage statuses win over earlier ones when updates arrive out of order.
STATUS_RANK = {"applied": 0, "rejected": 1, "moved_forward": 2}


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _now() -> str:
    return datetime.now(UTC).isoformat()


def known_message_ids(conn: sqlite3.Connection) -> set[str]:
    return {row["id"] for row in conn.execute("SELECT id FROM messages")}


def save_message(conn: sqlite3.Connection, msg: EmailMessage) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO messages VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (msg.id, msg.thread_id, msg.sender, msg.subject, msg.date.isoformat(),
         msg.snippet, msg.body, _now()),
    )


def row_to_message(row: sqlite3.Row) -> EmailMessage:
    return EmailMessage(
        id=row["id"], thread_id=row["thread_id"], sender=row["sender"],
        subject=row["subject"], date=datetime.fromisoformat(row["date"]),
        snippet=row["snippet"], body=row["body"],
    )


def unclassified_messages(conn: sqlite3.Connection, classifier: str) -> list[EmailMessage]:
    rows = conn.execute(
        """SELECT m.* FROM messages m
           LEFT JOIN classifications c ON c.message_id = m.id AND c.classifier = ?
           WHERE c.message_id IS NULL ORDER BY m.date""",
        (classifier,),
    )
    return [row_to_message(r) for r in rows]


def save_classification(conn: sqlite3.Connection, c: Classification, msg: EmailMessage) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO classifications VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (c.message_id, c.classifier, c.category.value, c.company, c.title, c.req_id,
         json.dumps([asdict(listing) for listing in c.listings]), _now()),
    )
    seen = msg.date.isoformat()
    if c.category is Category.JOB_ALERT:
        for listing in c.listings:
            _upsert_listing(conn, listing, seen)
    elif c.company and c.title:
        status = {
            Category.APPLICATION_CONFIRMATION: "applied",
            Category.REJECTION: "rejected",
            Category.MOVED_FORWARD: "moved_forward",
            # Scheduling implies an offered stage; the status rank keeps this idempotent.
            Category.INTERVIEW_SCHEDULING: "moved_forward",
        }.get(c.category)
        if status:
            _upsert_application(conn, c, status, seen)


def _upsert_listing(conn: sqlite3.Connection, listing: JobListing, seen: str) -> None:
    key = listing_key(listing.company, listing.title)
    conn.execute(
        """INSERT INTO listings (key, company, title, location, remote, salary, url,
                                 first_seen, last_seen)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(key) DO UPDATE SET
               last_seen = MAX(last_seen, excluded.last_seen),
               times_seen = times_seen + 1,
               salary = COALESCE(listings.salary, excluded.salary),
               url = COALESCE(listings.url, excluded.url)""",
        (key, listing.company, listing.title, listing.location,
         None if listing.remote is None else int(listing.remote),
         listing.salary, listing.url, seen, seen),
    )


def _upsert_application(conn: sqlite3.Connection, c: Classification, status: str,
                        seen: str) -> None:
    key = listing_key(c.company or "", c.title or "")
    existing = conn.execute(
        "SELECT status, applied_on FROM applications WHERE key = ?", (key,)
    ).fetchone()
    applied_on = seen if status == "applied" else None
    if existing is None:
        conn.execute(
            "INSERT INTO applications VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (key, c.company, c.title, c.req_id, status, applied_on, seen, c.message_id),
        )
        return
    new_status = (status if STATUS_RANK[status] >= STATUS_RANK[existing["status"]]
                  else existing["status"])
    conn.execute(
        """UPDATE applications SET status = ?, applied_on = COALESCE(applied_on, ?),
               updated_on = ?, last_message_id = ?, req_id = COALESCE(req_id, ?)
           WHERE key = ?""",
        (new_status, applied_on, seen, c.message_id, c.req_id, key),
    )


def applied_keys(conn: sqlite3.Connection) -> set[str]:
    return {row["key"] for row in conn.execute("SELECT key FROM applications")}
