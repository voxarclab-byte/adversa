# Research lab

The Research lab is a public page at `/research`. It does not require a sign-in. It is linked from the main nav and from the home views (the signed-out sign-in page and the signed-in dashboard). Published by Ramprakash Kalyanaraman.

Every card shows this label: `Research experiment, not independently replicated`.

## Catalog

Published cards live in `apps/console/public/research-lab/experiments.json`. Charts go in `apps/console/public/research-lab/charts/`. The page loads that JSON at runtime. An empty `experiments` array is the finished empty state: "No experiments published yet".

Do not invent results. If no batch file is ready, ship the empty catalog.

## Batch format

Drop a file at `/workspace/research-lab/batches/<YYYY-MM-DD>-<slug>.json`. A file may be one experiment object, an array, or `{ "experiments": [ ... ] }`. Each experiment needs:

| Field | Meaning |
| --- | --- |
| `title` | Card heading |
| `date` | ISO date, `YYYY-MM-DD` |
| `technique` | Technique under test |
| `what_tested` | What the trial ran |
| `baseline` | What it was compared with |
| `result` | Object or short text. Object fields: `metrics` (array of `{name, value, unit?}` or a name/value map), `n_seeds`, `confidence_interval` (`low`, `high`, optional `level`), optional `summary` |
| `caveats` | Limits of the trial (string or array of strings) |
| `plain_english` | Short takeaway |
| `chart_path` | Optional PNG path, next to the batch file, a local file, or already under `/research-lab/` |
| `extra_charts` | Optional extra PNG paths, copied the same way |
| `sources` | Array of `https://` URLs, or objects with a `url` |

Optional `slug` defaults to the file name. Internal fields such as `artifacts_dir` are dropped and are not published.

## How to add a batch

```bash
# 1. Save the JSON (and optional PNG with the same stem) in /workspace/research-lab/batches/
python3 scripts/import-research-batch.py

# 2. Review the catalog and charts, then commit
# 3. Deploy a preview, not production, and wait for approval
```

Pass one or more JSON paths to import only those files. Re-importing the same slug replaces the earlier card.

## Preview and production

The page is part of the web app. Deploy a Vercel preview first. Do not promote to production until the catalog and copy have been approved.
