from datetime import UTC, datetime

from conftest import make_msg

from jobtriage import store
from jobtriage.models import Category, Classification, JobListing


def test_save_message_is_idempotent(conn):
    msg = make_msg("1", "a@b.com", "hi")
    store.save_message(conn, msg)
    store.save_message(conn, msg)
    assert store.known_message_ids(conn) == {"1"}


def test_unclassified_is_per_classifier(conn):
    msg = make_msg("1", "a@b.com", "hi")
    store.save_message(conn, msg)
    store.save_classification(conn, Classification("1", "baseline", Category.OTHER), msg)
    assert store.unclassified_messages(conn, "baseline") == []
    assert len(store.unclassified_messages(conn, "llm")) == 1


def test_repeated_alerts_collapse(conn):
    for i in range(3):
        msg = make_msg(str(i), "jobalerts-noreply@linkedin.com", "x")
        store.save_message(conn, msg)
        store.save_classification(conn, Classification(
            str(i), "baseline", Category.JOB_ALERT,
            listings=[JobListing("Acme, Inc.", "Backend Engineer (Remote)")]), msg)
    rows = list(conn.execute("SELECT times_seen FROM listings"))
    assert len(rows) == 1 and rows[0]["times_seen"] == 3


def test_rejection_after_confirmation_updates_status(conn):
    applied = make_msg("a", "x@ashbyhq.com", "", date=datetime(2026, 10, 1, tzinfo=UTC))
    rejected = make_msg("r", "x@ashbyhq.com", "", date=datetime(2026, 10, 9, tzinfo=UTC))
    for msg, cat in [(applied, Category.APPLICATION_CONFIRMATION), (rejected, Category.REJECTION)]:
        store.save_message(conn, msg)
        store.save_classification(conn, Classification(msg.id, "baseline", cat,
                                                       company="Acme", title="SWE II"), msg)
    row = conn.execute("SELECT status, applied_on FROM applications").fetchone()
    assert row["status"] == "rejected"
    assert row["applied_on"].startswith("2026-10-01")


def test_late_arriving_confirmation_does_not_downgrade(conn):
    moved = make_msg("m", "x@y.com", "", date=datetime(2026, 10, 5, tzinfo=UTC))
    confirm = make_msg("c", "x@y.com", "", date=datetime(2026, 10, 2, tzinfo=UTC))
    for msg, cat in [(moved, Category.MOVED_FORWARD), (confirm, Category.APPLICATION_CONFIRMATION)]:
        store.save_message(conn, msg)
        store.save_classification(conn, Classification(msg.id, "baseline", cat,
                                                       company="Acme", title="SWE II"), msg)
    assert conn.execute("SELECT status FROM applications").fetchone()["status"] == "moved_forward"
