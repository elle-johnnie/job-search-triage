# Evals

The point of this folder: prove the LLM classifier is better than a keyword
baseline, per category, with numbers.

```bash
jobtriage label-export                      # writes evals/data/to_label.csv
# fill in "label" in any spreadsheet app, save as evals/data/labeled.csv
jobtriage eval --classifier baseline
jobtriage eval --classifier llm
```

Valid labels: `job_alert`, `application_confirmation`, `rejection`,
`moved_forward`, `interview_scheduling`, `recruiter_outreach`, `other`.

Each export carries over labels from your existing labeled file, so re-export after
ingesting more email and only the new rows are blank. Import message_id as text if
your spreadsheet app offers it; ids it converts to numbers are rejected on eval.

Labeling guideline (add a rule whenever a label is a judgment call):

- moved_forward vs interview_scheduling: a new stage (recruiter call, interview,
  assessment invite) is moved_forward, even if it includes a booking link. Arranging
  or rearranging the time for a stage already offered is interview_scheduling.

Labeling tips:

- Over-sample the hard cases. Alerts are easy and plentiful; a set that is 80%
  alerts will report great accuracy while hiding a bad rejection recall.
- Rejection recall is the metric that matters most. A missed rejection leaves a
  dead application in your tracker; a missed alert costs almost nothing.
- Write down a one-line rule whenever a label is a judgment call. That becomes
  your labeling guideline, and it usually belongs in the prompt too.
- Keep a changelog of prompt versions and their scores. "v3 added two few-shot
  rejections, recall 0.71 to 0.94" is an interview answer.

`evals/data/` is gitignored because it contains your real email.
