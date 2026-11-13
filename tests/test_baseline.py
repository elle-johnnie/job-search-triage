from conftest import make_msg

from jobtriage.classify.baseline import BaselineClassifier
from jobtriage.models import Category

clf = BaselineClassifier()


def test_linkedin_alert_extracts_listing():
    msg = make_msg("1", "jobalerts-noreply@linkedin.com", "Backend Engineer II at Acme Health")
    c = clf.classify(msg)
    assert c.category is Category.JOB_ALERT
    assert c.listings[0].company == "Acme Health"
    assert c.listings[0].title == "Backend Engineer II"


def test_indeed_alert_at_sign_format():
    c = clf.classify(make_msg("2", "donotreply@match.indeed.com", "Software Engineer II @ Example"))
    assert c.listings[0].company == "Example"


def test_polite_rejection_beats_thank_you():
    body = ("Thank you for applying. Unfortunately, we have decided to move forward with "
            "other candidates.")
    c = clf.classify(make_msg("3", "no-reply@us.greenhouse-mail.io", "Your application", body))
    assert c.category is Category.REJECTION


def test_confirmation():
    c = clf.classify(make_msg("4", "no-reply@ashbyhq.com", "Thanks for applying!",
                              "Thank you for applying for the Software Engineer role."))
    assert c.category is Category.APPLICATION_CONFIRMATION


def test_assessment_invite_moves_forward():
    c = clf.classify(make_msg("5", "support@hackerrankforwork.com", "Coding assessment",
                              "Here is your link to the coding challenge."))
    assert c.category is Category.MOVED_FORWARD


def test_human_sender_is_outreach():
    c = clf.classify(make_msg("6", "Jordan <jordan@example.com>", "Quick question",
                              "Saw your profile and wanted to connect about a role."))
    assert c.category is Category.RECRUITER_OUTREACH


def test_reschedule_is_scheduling():
    c = clf.classify(make_msg("7", "Sam <sam@example.com>", "Re: Interview with Example",
                              "Could we reschedule to Thursday? Here are a few time slots."))
    assert c.category is Category.INTERVIEW_SCHEDULING


def test_invite_with_booking_link_moves_forward():
    c = clf.classify(make_msg("8", "Sam <sam@example.com>", "Next steps with Example",
                              "We'd like to invite you to a technical interview. "
                              "Please share your availability."))
    assert c.category is Category.MOVED_FORWARD
