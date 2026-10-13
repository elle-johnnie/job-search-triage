"""Classifiers share one interface: EmailMessage in, Classification out."""

from __future__ import annotations

from typing import Protocol

from ..models import Classification, EmailMessage


class Classifier(Protocol):
    name: str

    def classify(self, msg: EmailMessage) -> Classification: ...


def get_classifier(name: str, model: str | None = None) -> Classifier:
    if name == "baseline":
        from .baseline import BaselineClassifier

        return BaselineClassifier()
    if name == "llm":
        from .llm import LLMClassifier

        return LLMClassifier(model=model)
    raise ValueError(f"Unknown classifier: {name!r} (expected 'baseline' or 'llm')")
