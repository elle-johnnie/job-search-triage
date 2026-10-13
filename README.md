# jobtriage

Reads job search email, classifies it with an LLM, tracks applications, and ranks
job alerts against a personal fit profile. Includes an eval harness that measures
the LLM classifier against a rule-based baseline.

```
Gmail (read-only) ──> ingest ──> SQLite <── classify (baseline | Claude API)
                                   │
                    ┌──────────────┼───────────────┐
                    v              v               v
             daily digest    weekly ESD tally    evals (precision/recall
          (actions, updates,  (3 activities,     per category, baseline
           ranked top picks)   log-ready table)   vs LLM)
```

## Status

| Piece | State |
|---|---|
| Gmail read-only ingest, SQLite store, dedup, CLI | Working |
| Rule-based baseline classifier | Working, intentionally simple |
| LLM classifier (Claude API, structured output via forced tool call) | Working, prompt is a first draft |
| Eval harness (per-class precision/recall, confusion pairs) | Working, needs your labels |
| GitHub Actions daily run with cached DB | Working, needs secrets |
| Fit scoring (`score.py`) | **Yours**: placeholder logic |
| ESD contact info extraction (`report.py`) | **Yours**: column says MISSING |
| Google Sheets mirror (`sheets.py`) | **Yours**: phase 2 stub |
| TypeScript tracker UI (`web/`) | **Yours**: phase 3 |

Search the code for `TODO(LJ)` to find each one.

## Setup

### 1. Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # add ANTHROPIC_API_KEY
pytest
```

### 2. Gmail OAuth

1. In Google Cloud Console, create a project and enable the **Gmail API**.
2. Configure the OAuth consent screen (External, add yourself as a test user).
3. Create an OAuth client ID of type **Desktop app** and download it as
   `credentials.json` in the repo root (gitignored).
4. Run `jobtriage auth`. A browser window opens; approve read-only access.

**Gotcha:** while the consent screen's publishing status is *Testing*, Google
expires refresh tokens after 7 days, and your CI will start failing a week after
setup. Set the app to *In production* (it will stay unverified, which is fine for
your own account; you'll click through a warning once).

### 3. First run

```bash
jobtriage ingest --days 60
jobtriage classify --classifier baseline
jobtriage digest
jobtriage tally
```

### 4. Scheduled runs on GitHub Actions

Run `jobtriage auth --print-secrets` and add `GMAIL_CLIENT_ID`,
`GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`, and `ANTHROPIC_API_KEY` as
repository secrets.

**Keep this repo private while it runs on your real inbox.** The database lives
in the Actions cache, and pull requests from forks of a public repo can restore
caches from the base branch. When you want it in your portfolio, publish a fresh
public repo with the code only (no Actions history, no cache).

## Design notes

- **Gmail is the source of truth.** Writes are idempotent and keyed by message
  id, so a lost database is rebuilt with `ingest --days 90`. This is what makes
  storing the DB in an evictable cache acceptable.
- **Read-only by construction.** The only OAuth scope is `gmail.readonly`.
- **Baseline first.** The keyword classifier exists to give the LLM a number to
  beat. See `evals/README.md`.
- **Dedup by normalized key.** LinkedIn resends roles and Workday sends two
  confirmations per application; `dedup.listing_key` collapses both, and the same
  key links alerts to applications so you're never re-shown a role you applied to.

## Commands

| Command | What it does |
|---|---|
| `jobtriage auth [--print-secrets]` | OAuth flow; optionally print CI secrets |
| `jobtriage ingest --days N` | Fetch new job email |
| `jobtriage classify --classifier baseline\|llm` | Classify unclassified messages |
| `jobtriage digest [--out FILE]` | Daily digest (Mondays cover the weekend) |
| `jobtriage tally [--out FILE]` | This week's activities in ESD log format |
| `jobtriage label-export` | Export messages for hand-labeling |
| `jobtriage eval --classifier baseline\|llm` | Score a classifier on your labels |
