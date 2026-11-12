"""Classifier evaluation against hand-labeled emails.

Workflow:
  1. `jobtriage label-export` writes evals/data/to_label.csv with each stored
     message. Labels from an existing labeled file are carried over, so the
     labeled set can grow across exports.
  2. Fill in the label column in any spreadsheet app and save as labeled.csv.
     Over-sample the hard cases: rejections, recruiter emails, assessment invites.
  3. `jobtriage eval --classifier baseline` and `--classifier llm` to compare.
     Each run lists the misclassified message_ids so you can inspect them.

Both .csv and .jsonl label files are supported; the extension decides the format.

Labeled data contains your real email, so evals/data/ is gitignored. If you want
eval cases in the public repo, write redacted fixtures by hand.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from .models import Category

LABEL_FIELDS = ["message_id", "label", "sender", "subject", "snippet"]
EVAL_DIR = Path("evals/data")
# Gmail ids are lowercase hex. Spreadsheets sometimes turn ids like "19e4..." into
# numbers in scientific notation; this pattern catches that before it skews an eval.
_MESSAGE_ID = re.compile(r"^[0-9a-f]{10,}$")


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


def default_labels_path(directory: Path = EVAL_DIR) -> Path:
    """labeled.csv if it exists, else labeled.jsonl."""
    csv_path = directory / "labeled.csv"
    return csv_path if csv_path.exists() else directory / "labeled.jsonl"


def _read_rows(path: Path) -> Iterator[tuple[int, dict]]:
    """Yield (line number, row) from a .csv or .jsonl label file."""
    if path.suffix == ".csv":
        # utf-8-sig strips the byte-order mark Excel adds when saving UTF-8 CSV.
        with path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                yield reader.line_num, row
        return
    for line_no, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            raise ValueError(f"{path}:{line_no}: not valid JSON ({e.msg}). JSONL needs one "
                             "complete object per line; was the file reformatted?") from None
        yield line_no, row


def load_labels(path: Path) -> dict[str, str]:
    labels = {}
    valid = {c.value for c in Category}
    for line_no, row in _read_rows(path):
        label = (row.get("label") or "").strip().lower()
        if not label:
            continue
        if label not in valid:
            raise ValueError(f"{path}:{line_no}: unknown label {label!r}; expected one of {valid}")
        message_id = (row.get("message_id") or "").strip()
        if not _MESSAGE_ID.match(message_id):
            raise ValueError(f"{path}:{line_no}: message_id {message_id!r} is not a Gmail id. "
                             "A spreadsheet may have converted it to a number; import that "
                             "column as text.")
        labels[message_id] = label
    return labels


def write_label_rows(path: Path, rows: list[dict]) -> None:
    """Write label rows as .csv or .jsonl, chosen by the file extension."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".csv":
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=LABEL_FIELDS, quoting=csv.QUOTE_ALL)
            writer.writeheader()
            writer.writerows({k: row.get(k, "") for k in LABEL_FIELDS} for row in rows)
        return
    with path.open("w") as f:
        for row in rows:
            f.write(json.dumps({k: row.get(k, "") for k in LABEL_FIELDS}) + "\n")


@dataclass
class Miss:
    message_id: str
    expected: str
    predicted: str
    subject: str


def render_report(classifier: str, metrics: dict[str, ClassMetrics], accuracy: float,
                  confusion: Counter, misses: list[Miss] | None = None) -> str:
    lines = [f"Classifier: {classifier}   accuracy: {accuracy:.1%}   n={sum(confusion.values())}",
             "", f"{'category':<26}{'precision':>10}{'recall':>10}{'f1':>8}{'n':>6}"]
    for label, m in metrics.items():
        lines.append(f"{label:<26}{m.precision:>10.2f}{m.recall:>10.2f}{m.f1:>8.2f}"
                     f"{m.support:>6}")
    mistakes = [(k, n) for k, n in confusion.most_common() if k[0] != k[1]]
    if mistakes:
        lines += ["", "Most common confusions (expected -> predicted):"]
        lines += [f"  {e} -> {p}: {n}" for (e, p), n in mistakes[:5]]
    if misses:
        lines += ["", "Misclassified (message_id  expected -> predicted  subject):"]
        for m in sorted(misses, key=lambda m: (m.expected, m.predicted)):
            subject = m.subject if len(m.subject) <= 60 else m.subject[:57] + "..."
            lines.append(f"  {m.message_id}  {m.expected} -> {m.predicted}  {subject}")
    return "\n".join(lines)
