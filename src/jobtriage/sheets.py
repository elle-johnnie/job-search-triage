"""Mirror the applications table to a Google Sheet (phase 2).

SQLite stays the source of truth; the Sheet is the human-friendly view you can
eyeball, sort, and share. One-way sync: never read edits back from the Sheet.

TODO(LJ): Implement when you're ready.
  - Add the spreadsheets scope to gmail.SCOPES and re-run `jobtriage auth`.
  - Write the full applications table on each run (simple and idempotent beats
    clever diffing at this size).
  - Column order should match the ESD log so the Sheet doubles as your record.
"""

from __future__ import annotations

import sqlite3


def sync_applications(conn: sqlite3.Connection, spreadsheet_id: str) -> None:
    raise NotImplementedError("Sheets sync is phase 2. See the module docstring.")
