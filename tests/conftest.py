"""Synthetic fixtures. Never put real email in tests; this repo may go public."""

from datetime import UTC, datetime

import pytest

from jobtriage import store
from jobtriage.models import EmailMessage


def make_msg(id: str, sender: str, subject: str, body: str = "",
             date: datetime | None = None) -> EmailMessage:
    return EmailMessage(id=id, thread_id=f"t-{id}", sender=sender, subject=subject,
                        date=date or datetime(2026, 10, 13, 16, 0, tzinfo=UTC),
                        snippet=body[:120], body=body)


@pytest.fixture
def conn(tmp_path):
    c = store.connect(tmp_path / "test.db")
    yield c
    c.close()
