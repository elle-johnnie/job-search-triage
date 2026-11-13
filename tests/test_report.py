from datetime import UTC, datetime

from conftest import make_msg

from jobtriage import store
from jobtriage.models import Category, Classification
from jobtriage.report import render_digest, render_tally, week_bounds


def test_week_is_sunday_through_saturday_pacific():
    # Tuesday 2026-10-13, 4pm Pacific
    start, end = week_bounds(datetime(2026, 10, 13, 23, 0, tzinfo=UTC))
    assert (start.year, start.month, start.day, start.hour) == (2026, 10, 11, 0)
    assert (end.month, end.day) == (10, 17)


def test_sunday_starts_a_new_week():
    start, _ = week_bounds(datetime(2026, 10, 11, 19, 0, tzinfo=UTC))  # Sunday noon Pacific
    assert start.day == 11


def test_tally_counts_this_week_only(conn):
    cases = [("old", datetime(2026, 10, 9, 18, tzinfo=UTC), "Old Co"),
             ("new", datetime(2026, 10, 12, 18, tzinfo=UTC), "New Co")]
    for mid, date, company in cases:
        msg = make_msg(mid, "x@ashbyhq.com", "Thanks for applying", date=date)
        store.save_message(conn, msg)
        store.save_classification(conn, Classification(
            mid, "baseline", Category.APPLICATION_CONFIRMATION, company=company,
            title="Engineer II"), msg)
    text = render_tally(conn, "baseline", datetime(2026, 10, 13, 23, tzinfo=UTC))
    assert text.startswith("# 1 of 3 activities, week ending 10/17/2026")
    assert "New Co" in text and "Old Co" not in text
    assert "2 more needed" in text


def test_tally_counts_one_interview_per_employer(conn):
    emails = [("i1", Category.MOVED_FORWARD), ("i2", Category.INTERVIEW_SCHEDULING),
              ("i3", Category.INTERVIEW_SCHEDULING)]
    for mid, cat in emails:
        msg = make_msg(mid, "sam@example.com", "Interview", date=datetime(2026, 10, 12, 18, tzinfo=UTC))
        store.save_message(conn, msg)
        store.save_classification(conn, Classification(mid, "baseline", cat, company="Example"), msg)
    text = render_tally(conn, "baseline", datetime(2026, 10, 13, 23, tzinfo=UTC))
    assert text.startswith("# 1 of 3 activities")
    assert text.count("| Interview |") == 1


def test_scheduling_is_an_action_item(conn):
    msg = make_msg("s1", "sam@example.com", "Can you do Thursday?",
                   date=datetime(2026, 10, 13, 18, tzinfo=UTC))
    store.save_message(conn, msg)
    store.save_classification(conn, Classification("s1", "baseline",
                                                    Category.INTERVIEW_SCHEDULING), msg)
    text = render_digest(conn, "baseline", {}, datetime(2026, 10, 13, tzinfo=UTC))
    assert "Can you do Thursday?" in text.split("## Application updates")[0]
