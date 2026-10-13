"""Read-only Gmail access.

Two auth modes:
- Local: browser OAuth flow using credentials.json, cached in token.json.
- CI: credentials rebuilt from GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET / GMAIL_REFRESH_TOKEN.

The only scope requested is gmail.readonly. This tool never modifies your mailbox.
"""

from __future__ import annotations

import base64
import os
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from .models import EmailMessage

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
TOKEN_URI = "https://oauth2.googleapis.com/token"

# Senders worth ingesting. Gmail search does the first pass of filtering so we
# never pull your whole inbox. Add senders here as you discover new ATS domains.
JOB_SENDERS = [
    "linkedin.com",
    "indeed.com",
    "greenhouse-mail.io",
    "greenhouse.io",
    "hire.lever.co",
    "ashbyhq.com",
    "myworkday.com",
    "smartrecruiters.com",
    "icims.com",
    "hackerrankforwork.com",
    "codesignal.com",
]
JOB_KEYWORDS = ['"thank you for applying"', '"your application"', "recruiter", "interview"]


def build_query(days: int) -> str:
    senders = " OR ".join(f"from:{s}" for s in JOB_SENDERS)
    keywords = " OR ".join(JOB_KEYWORDS)
    return f"newer_than:{days}d ({senders} OR {keywords})"


def get_credentials(credentials_path: Path = Path("credentials.json"),
                    token_path: Path = Path("token.json")):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    refresh_token = os.environ.get("GMAIL_REFRESH_TOKEN")
    if refresh_token:
        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            client_id=os.environ["GMAIL_CLIENT_ID"],
            client_secret=os.environ["GMAIL_CLIENT_SECRET"],
            token_uri=TOKEN_URI,
            scopes=SCOPES,
        )
        creds.refresh(Request())
        return creds

    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        from google_auth_oauthlib.flow import InstalledAppFlow

        flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), SCOPES)
        creds = flow.run_local_server(port=0)
    token_path.write_text(creds.to_json())
    return creds


def _header(headers: list[dict], name: str) -> str:
    for h in headers:
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


def _decode_body(payload: dict) -> str:
    """Prefer text/plain; fall back to the first decodable part."""
    def walk(part: dict) -> Iterator[dict]:
        yield part
        for child in part.get("parts", []) or []:
            yield from walk(child)

    parts = list(walk(payload))
    for mime in ("text/plain", "text/html"):
        for part in parts:
            data = part.get("body", {}).get("data")
            if part.get("mimeType") == mime and data:
                return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
    return ""


def parse_message(raw: dict) -> EmailMessage:
    headers = raw["payload"].get("headers", [])
    return EmailMessage(
        id=raw["id"],
        thread_id=raw["threadId"],
        sender=_header(headers, "From"),
        subject=_header(headers, "Subject"),
        date=datetime.fromtimestamp(int(raw["internalDate"]) / 1000, tz=UTC),
        snippet=raw.get("snippet", ""),
        body=_decode_body(raw["payload"]),
    )


def fetch_messages(days: int, skip_ids: set[str] | None = None) -> Iterator[EmailMessage]:
    """Yield job-related messages from the last `days` days, skipping ones already stored."""
    from googleapiclient.discovery import build

    skip_ids = skip_ids or set()
    service = build("gmail", "v1", credentials=get_credentials(), cache_discovery=False)
    users = service.users()
    request = users.messages().list(userId="me", q=build_query(days), maxResults=100)
    while request is not None:
        response = request.execute()
        for ref in response.get("messages", []):
            if ref["id"] in skip_ids:
                continue
            raw = users.messages().get(userId="me", id=ref["id"], format="full").execute()
            yield parse_message(raw)
        request = users.messages().list_next(request, response)
