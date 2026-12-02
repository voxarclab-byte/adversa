# Research lab catalog

This folder is the static catalog rendered at `/research`.

- `experiments.json` holds the published cards. Ship an empty `experiments` array until a batch is approved.
- Put chart PNGs in `charts/` and point each card's `chart_path` at `/research-lab/charts/<file>.png`.

Do not invent results. To add a batch from `/workspace/research-lab/batches/<YYYY-MM-DD>-<slug>.json`, run:

```bash
python3 scripts/import-research-batch.py
```

Then commit the updated catalog, deploy a preview, and wait for approval before production.
