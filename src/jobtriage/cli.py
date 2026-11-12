"""Command-line entry point: `jobtriage <command>`."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from . import store
from .config import load_settings
from .report import PACIFIC, render_digest, render_tally


def cmd_auth(args, settings) -> int:
    from .gmail import get_credentials

    creds = get_credentials()
    print("Authenticated. token.json written.")
    if args.print_secrets:
        print("\nAdd these as GitHub repository secrets:")
        print(f"GMAIL_CLIENT_ID={creds.client_id}")
        print(f"GMAIL_CLIENT_SECRET={creds.client_secret}")
        print(f"GMAIL_REFRESH_TOKEN={creds.refresh_token}")
    return 0


def cmd_ingest(args, settings) -> int:
    from .gmail import fetch_messages

    conn = store.connect(settings.db_path)
    count = 0
    for msg in fetch_messages(args.days, skip_ids=store.known_message_ids(conn)):
        store.save_message(conn, msg)
        count += 1
    conn.commit()
    print(f"Ingested {count} new messages.")
    return 0


def cmd_classify(args, settings) -> int:
    from .classify import get_classifier

    conn = store.connect(settings.db_path)
    classifier = get_classifier(args.classifier, settings.model)
    pending = store.unclassified_messages(conn, classifier.name)
    for msg in pending:
        store.save_classification(conn, classifier.classify(msg), msg)
        conn.commit()  # Commit per message so a crash midway loses nothing.
    print(f"Classified {len(pending)} messages with {classifier.name}.")
    return 0


def _write(text: str, out: str | None) -> None:
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text)
        print(f"Wrote {out}")
    else:
        print(text)


def cmd_digest(args, settings) -> int:
    from .score import load_profile

    conn = store.connect(settings.db_path)
    now = datetime.now(UTC)
    # Mondays cover the weekend.
    hours = args.since_hours or (72 if now.astimezone(PACIFIC).weekday() == 0 else 24)
    text = render_digest(conn, args.classifier, load_profile(settings.profile_path),
                         now - timedelta(hours=hours))
    _write(text, args.out)
    return 0


def cmd_tally(args, settings) -> int:
    conn = store.connect(settings.db_path)
    _write(render_tally(conn, args.classifier, datetime.now(UTC)), args.out)
    return 0


def cmd_label_export(args, settings) -> int:
    from .evals import default_labels_path, load_labels, write_label_rows

    existing_path = Path(args.labels) if args.labels else default_labels_path()
    existing = load_labels(existing_path) if existing_path.exists() else {}
    conn = store.connect(settings.db_path)
    rows = [{"message_id": r["id"], "label": existing.get(r["id"], ""), "sender": r["sender"],
             "subject": r["subject"], "snippet": r["snippet"]}
            for r in conn.execute("SELECT id, sender, subject, snippet FROM messages "
                                  "ORDER BY date DESC")]
    out = Path(args.out)
    write_label_rows(out, rows)
    carried = sum(1 for r in rows if r["label"])
    print(f"Wrote {len(rows)} rows to {out} ({carried} labels carried over from "
          f"{existing_path if existing else 'nothing'}).")
    print(f"Fill in 'label', save as {out.with_name('labeled' + out.suffix)}, "
          "then run `jobtriage eval`.")
    return 0


def cmd_eval(args, settings) -> int:
    from .classify import get_classifier
    from .evals import Miss, compute_metrics, default_labels_path, load_labels, render_report

    labels_path = Path(args.labels) if args.labels else default_labels_path()
    if not labels_path.exists():
        print(f"No label file at {labels_path}. Run `jobtriage label-export` first.",
              file=sys.stderr)
        return 1
    labels = load_labels(labels_path)
    if not labels:
        print(f"No labeled rows in {labels_path}.", file=sys.stderr)
        return 1
    print(f"Labels: {labels_path}", file=sys.stderr)
    conn = store.connect(settings.db_path)
    classifier = get_classifier(args.classifier, settings.model)
    pairs, misses = [], []
    for message_id, expected in labels.items():
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
        if row is None:
            print(f"warning: {message_id} not in database, skipping", file=sys.stderr)
            continue
        # Classify fresh rather than reading stored results, so prompt edits are measured.
        predicted = classifier.classify(store.row_to_message(row)).category.value
        pairs.append((expected, predicted))
        if predicted != expected:
            misses.append(Miss(message_id, expected, predicted, row["subject"] or ""))
    print(render_report(classifier.name, *compute_metrics(pairs), misses))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jobtriage", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("auth", help="Run the Gmail OAuth flow on your machine")
    p.add_argument("--print-secrets", action="store_true",
                   help="Print values to store as GitHub Actions secrets")
    p.set_defaults(func=cmd_auth)

    p = sub.add_parser("ingest", help="Fetch new job search email from Gmail")
    p.add_argument("--days", type=int, default=3)
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("classify", help="Classify messages not yet classified")
    p.add_argument("--classifier", choices=["baseline", "llm"], default="baseline")
    p.set_defaults(func=cmd_classify)

    p = sub.add_parser("digest", help="Render the daily digest")
    p.add_argument("--classifier", choices=["baseline", "llm"], default="baseline")
    p.add_argument("--since-hours", type=int)
    p.add_argument("--out")
    p.set_defaults(func=cmd_digest)

    p = sub.add_parser("tally", help="Render this week's ESD activity tally")
    p.add_argument("--classifier", choices=["baseline", "llm"], default="baseline")
    p.add_argument("--out")
    p.set_defaults(func=cmd_tally)

    p = sub.add_parser("label-export", help="Export messages for hand-labeling")
    p.add_argument("--out", default="evals/data/to_label.csv",
                   help="Output file; .csv or .jsonl by extension")
    p.add_argument("--labels", help="Existing labels to carry over "
                   "(default: evals/data/labeled.csv, else labeled.jsonl)")
    p.set_defaults(func=cmd_label_export)

    p = sub.add_parser("eval", help="Score a classifier against labeled emails")
    p.add_argument("--classifier", choices=["baseline", "llm"], default="baseline")
    p.add_argument("--labels", help="Label file, .csv or .jsonl "
                   "(default: evals/data/labeled.csv, else labeled.jsonl)")
    p.set_defaults(func=cmd_eval)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args, load_settings())


if __name__ == "__main__":
    sys.exit(main())
