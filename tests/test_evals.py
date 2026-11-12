import json

import pytest

from jobtriage.evals import Miss, compute_metrics, load_labels, render_report, write_label_rows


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
        {"message_id": "aaaaaaaaaaaaaaa1", "label": "rejection"},
        {"message_id": "aaaaaaaaaaaaaaa2", "label": ""},
    ]))
    assert load_labels(path) == {"aaaaaaaaaaaaaaa1": "rejection"}

    path.write_text(json.dumps({"message_id": "aaaaaaaaaaaaaaa3", "label": "rejected"}))
    with pytest.raises(ValueError, match="unknown label"):
        load_labels(path)


ROWS = [
    {"message_id": "19a2b3c4d5e6f701", "label": "rejection", "sender": "a@b.co",
     "subject": 'Re: "Engineer II", next steps', "snippet": "Thanks,\nwe decided not to proceed"},
    {"message_id": "19a2b3c4d5e6f702", "label": "", "sender": "c@d.co",
     "subject": "New jobs for you", "snippet": "5 new roles"},
]


@pytest.mark.parametrize("name", ["labeled.csv", "labeled.jsonl"])
def test_label_rows_round_trip(tmp_path, name):
    path = tmp_path / name
    write_label_rows(path, ROWS)
    assert load_labels(path) == {"19a2b3c4d5e6f701": "rejection"}


def test_csv_with_excel_bom_and_capitalized_label(tmp_path):
    path = tmp_path / "labeled.csv"
    path.write_text("\ufeffmessage_id,label,subject\n19a2b3c4d5e6f701,Rejection,x\n",
                    encoding="utf-8")
    assert load_labels(path) == {"19a2b3c4d5e6f701": "rejection"}


def test_spreadsheet_mangled_id_is_reported_with_line(tmp_path):
    path = tmp_path / "labeled.csv"
    path.write_text("message_id,label\n1.9E+20,rejection\n")
    with pytest.raises(ValueError, match=r"labeled.csv:2: message_id '1.9E\+20'"):
        load_labels(path)


def test_reformatted_jsonl_names_the_line(tmp_path):
    path = tmp_path / "labeled.jsonl"
    path.write_text('{\n  "message_id": "19a2b3c4d5e6f701",\n  "label": "rejection"\n}\n')
    with pytest.raises(ValueError, match=r"labeled.jsonl:1: not valid JSON"):
        load_labels(path)


def test_report_lists_misses_with_message_ids():
    pairs = [("rejection", "other"), ("job_alert", "job_alert")]
    misses = [Miss("19a2b3c4d5e6f701", "rejection", "other", "Your application")]
    report = render_report("llm", *compute_metrics(pairs), misses)
    assert "19a2b3c4d5e6f701  rejection -> other  Your application" in report
