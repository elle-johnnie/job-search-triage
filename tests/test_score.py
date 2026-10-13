"""Starter tests for score.py. Add one per rule as you replace the placeholder."""

from pathlib import Path

from jobtriage.score import load_profile, score_listing

PROFILE = load_profile(Path(__file__).parent.parent / "fit_profile.yaml")


def test_excluded_levels_are_dropped():
    score, _ = score_listing("Acme", "Principal Software Engineer", None, True, PROFILE)
    assert score == float("-inf")


def test_domain_fit_beats_generic():
    fit, _ = score_listing("Acme", "Software Engineer II, Personalization", None, True, PROFILE)
    generic, _ = score_listing("Acme", "Software Engineer II", None, True, PROFILE)
    assert fit > generic
