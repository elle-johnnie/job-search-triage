"""Classifier evaluation against hand-labeled emails.

Workflow:
  1. `jobtriage label-export` writes evals/data/to_label.jsonl with each stored
     message and a blank "label" field.
  2. Fill in the label for 50 to 100 emails (copy the file to labeled.jsonl first).
     Over-sample the hard cases: rejections, recruiter emails, assessment invites.
  3. `jobtriage eval --classifier baseline` and `--classifier llm` to compare.

Labeled data contains your real email, so evals/data/ is gitignored. If you want
eval cases in the public repo, write redacted fixtures by hand.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from .models import Category


@dataclass
class ClassMetrics:
    precision: float
    recall: float
    f1: float
    support: int


def compute_metrics(pairs: list[tuple[str, str]]) -> tuple[dict[str, ClassMetrics], float,
                                                           Counter]:
    """pairs = [(expected, predicted), ...] -> (per-class metrics, accuracy, confusion)."""
    confusion: Counter = Counter(pairs)
    labels = sorted({e for e, _ in pairs} | {p for _, p in pairs})
    tp = defaultdict(int)
    fp = defaultdict(int)
    fn = defaultdict(int)
    for (expected, predicted), n in confusion.items():
        if expected == predicted:
            tp[expected] += n
        else:
            fp[predicted] += n
            fn[expected] += n

    metrics = {}
    for label in labels:
        p_den, r_den = tp[label] + fp[label], tp[label] + fn[label]
        precision = tp[label] / p_den if p_den else 0.0
        recall = tp[label] / r_den if r_den else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        metrics[label] = ClassMetrics(precision, recall, f1, r_den)
    accuracy = sum(tp.values()) / len(pairs) if pairs else 0.0
    return metrics, accuracy, confusion


def load_labels(path: Path) -> dict[str, str]:
    labels = {}
    valid = {c.value for c in Category}
    for line_no, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        label = (row.get("label") or "").strip()
        if not label:
            continue
        if label not in valid:
            raise ValueError(f"{path}:{line_no}: unknown label {label!r}; expected one of {valid}")
        labels[row["message_id"]] = label
    return labels


def render_report(classifier: str, metrics: dict[str, ClassMetrics], accuracy: float,
                  confusion: Counter) -> str:
    lines = [f"Classifier: {classifier}   accuracy: {accuracy:.1%}   n={sum(confusion.values())}",
             "", f"{'category':<26}{'precision':>10}{'recall':>10}{'f1':>8}{'n':>6}"]
    for label, m in metrics.items():
        lines.append(f"{label:<26}{m.precision:>10.2f}{m.recall:>10.2f}{m.f1:>8.2f}"
                     f"{m.support:>6}")
    mistakes = [(k, n) for k, n in confusion.most_common() if k[0] != k[1]]
    if mistakes:
        lines += ["", "Most common confusions (expected -> predicted):"]
        lines += [f"  {e} -> {p}: {n}" for (e, p), n in mistakes[:5]]
    return "\n".join(lines)
