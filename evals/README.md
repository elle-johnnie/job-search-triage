# Evals

The point of this folder: prove the LLM classifier is better than a keyword
baseline, per category, with numbers.

```bash
jobtriage label-export                      # writes evals/data/to_label.jsonl
cp evals/data/to_label.jsonl evals/data/labeled.jsonl
# fill in "label" for 50 to 100 rows
jobtriage eval --classifier baseline
jobtriage eval --classifier llm
```

Valid labels: `job_alert`, `application_confirmation`, `rejection`,
`moved_forward`, `recruiter_outreach`, `other`.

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
