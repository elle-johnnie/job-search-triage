import json

import pytest

from jobtriage.evals import compute_metrics, load_labels


def test_metrics_hand_computed():
    pairs = [("rejection", "rejection"), ("rejection", "application_confirmation"),
             ("application_confirmation", "application_confirmation"),
             ("job_alert", "job_alert")]
    metrics, accuracy, confusion = compute_metrics(pairs)
    assert accuracy == 0.75
    assert metrics["rejection"].recall == 0.5
    assert metrics["rejection"].precision == 1.0
    assert metrics["application_confirmation"].precision == 0.5
    assert confusion[("rejection", "application_confirmation")] == 1


def test_load_labels_skips_blank_and_rejects_typos(tmp_path):
    path = tmp_path / "labeled.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in [
        {"message_id": "1", "label": "rejection"},
        {"message_id": "2", "label": ""},
    ]))
    assert load_labels(path) == {"1": "rejection"}

    path.write_text(json.dumps({"message_id": "3", "label": "rejected"}))
    with pytest.raises(ValueError, match="unknown label"):
        load_labels(path)
