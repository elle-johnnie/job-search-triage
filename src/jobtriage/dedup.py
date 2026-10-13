"""Stable keys for collapsing duplicates.

LinkedIn resends the same role repeatedly, and Workday sends two confirmations per
application, so (company, title) needs a normalized key that survives cosmetic noise.
"""

from __future__ import annotations

import re

_REQ_ID = re.compile(r"\b(?:jr|req|r)[-_ ]?\d{3,}\b", re.IGNORECASE)
_PARENS = re.compile(r"\([^)]*\)")
_NON_WORD = re.compile(r"[^a-z0-9]+")
_COMPANY_SUFFIXES = re.compile(
    r"\b(inc|llc|ltd|corp|corporation|company|co|incorporated)\b\.?", re.IGNORECASE
)
_TITLE_NOISE = re.compile(r"\b(remote|hybrid|on[- ]?site|evergreen|open|us|usa)\b", re.IGNORECASE)


def normalize_company(company: str) -> str:
    text = _COMPANY_SUFFIXES.sub(" ", company.lower())
    return _NON_WORD.sub(" ", text).strip()


def normalize_title(title: str) -> str:
    text = _PARENS.sub(" ", title)
    text = _REQ_ID.sub(" ", text)
    text = _TITLE_NOISE.sub(" ", text.lower())
    text = text.replace("sr.", "senior").replace("sr ", "senior ")
    return _NON_WORD.sub(" ", text).strip()


def listing_key(company: str, title: str) -> str:
    return f"{normalize_company(company)}|{normalize_title(title)}"
