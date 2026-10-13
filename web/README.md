# Web view (TypeScript, phase 3)

A small read-only tracker UI over the applications and listings data. This is
where the TypeScript and React practice lives.

Suggested shape, smallest version first:

1. Add `jobtriage export --out web/public/data.json` on the Python side (applications,
   top listings, weekly tally counts). Keep the JSON contract small and typed.
2. Vite + React + TypeScript app that renders it: a pipeline board
   (applied / moved forward / rejected) and a weekly activity bar.
3. Define the JSON shape once as TypeScript types, and validate it at load time
   (zod or a hand-written guard) so a Python change can't silently break the UI.

Don't deploy it publicly with real data in it. Run locally, or build it against
redacted fixture data for the portfolio screenshot.
