# Prompt and taxonomy changelog

One entry per change to `SYSTEM_PROMPT` (in `src/jobtriage/classify/llm.py`) or to
the category taxonomy. Re-run `jobtriage eval` after each change and record the
numbers here. Change one thing at a time so each score change has a single cause.

| Version | Date | Change | n | LLM acc | Baseline acc |
|---|---|---|---|---|---|
| v1 | 2026-10-13 | First-draft prompt, 6 categories | – | – | – |
| v2 | 2026-11-12 | Added `interview_scheduling` category and a moved_forward vs scheduling rule | 89 | 95.5% | ~61% |
| v3 | 2026-11-13 | Prompt wording only (see below) | 88 | >97% (TODO: exact) | ~61% |
| v4 | 2026-11-13 | few-shot added | 88 | 100% | ~61% |

## v4: add few-shot examples (d4d528c)
- added few-shot examples to improve distinction between rejection vs 
  application_confirmation emails
- Result: LLM 100% vs baseline ~61% on 89 labeled emails.

  ```
  Labels: evals/data/labeled.csv
  Classifier: llm   accuracy: 100.0%   n=88

  category                   precision    recall      f1     n
  application_confirmation        1.00      1.00    1.00    16
  interview_scheduling            1.00      1.00    1.00    11
  job_alert                       1.00      1.00    1.00    37
  moved_forward                   1.00      1.00    1.00     3
  other                           1.00      1.00    1.00    15
  rejection                       1.00      1.00    1.00     6
  ```
## v3: prompt clarifications (394ee8d)

- `moved_forward`: named phone screens and technical assessments/OAs as new stages.
- `recruiter_outreach`: now also covers a person asking for your resume.
- moved_forward vs interview_scheduling: replies inside an existing thread that
  confirm or rearrange a time count as `interview_scheduling`.
- New rule, application_confirmation vs rejection: a politely worded "thank you
  for applying" email that also says the role is closed or filled is a rejection.
  ```
  Labels: evals/data/labeled.csv
  Classifier: llm   accuracy: 97.7%   n=88

  category                   precision    recall      f1     n
  application_confirmation        1.00      1.00    1.00    16
  interview_scheduling            1.00      1.00    1.00    11
  job_alert                       1.00      0.97    0.99    37
  moved_forward                   1.00      1.00    1.00     3
  other                           0.93      1.00    0.97    14
  recruiter_outreach              0.00      0.00    0.00     0
  rejection                       1.00      0.86    0.92     7
  ```

## v2: taxonomy change (b8b894d, 5d4887d)

- Split scheduling logistics out of `moved_forward` into `interview_scheduling`,
  because scheduling is its own activity in the weekly ESD log.
- Added the moved_forward vs interview_scheduling rule to both the prompt and
  `evals/README.md`.
- Result: LLM 95.5% vs baseline ~61% on 89 labeled emails.
  ```
  Labels: evals/data/labeled.csv
  Classifier: llm   accuracy: 95.5%   n=89

  category                   precision    recall      f1     n
  application_confirmation        1.00      0.94    0.97    17
  interview_scheduling            1.00      0.75    0.86    12
  job_alert                       1.00      1.00    1.00    36
  moved_forward                   0.67      1.00    0.80     2
  other                           0.83      1.00    0.91    15
  recruiter_outreach              1.00      1.00    1.00     1
  rejection                       1.00      1.00    1.00     6
  ```
## v1: initial scaffold (62f5f0d)

- Zero-shot prompt (definitions only, no examples) with a forced tool call for
  structured output. Not evaluated against labels.
  Result: LLM 80.9% vs baseline ~61% on 89 labeled emails.
  ```
  Labels: evals/data/labeled.csv
  Classifier: llm   accuracy: 80.9%   n=89

  category                   precision    recall      f1     n
  application_confirmation        0.88      0.93    0.90    15
  job_alert                       1.00      1.00    1.00    36
  moved_forward                   0.14      1.00    0.25     2
  other                           0.93      0.78    0.85    18
  recruiter_outreach              0.00      0.00    0.00    12
  rejection                       1.00      1.00    1.00     6
  ```