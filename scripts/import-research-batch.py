#!/usr/bin/env python3
"""Copy research-lab batch JSON and charts into the console static catalog.

Reads /workspace/research-lab/batches/<YYYY-MM-DD>-<slug>.json by default,
validates required fields, copies any PNG, and updates
apps/console/public/research-lab/experiments.json.

This script never invents results. Incomplete files are skipped.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "apps" / "console" / "public" / "research-lab" / "experiments.json"
CHARTS = CATALOG.parent / "charts"
DEFAULT_BATCHES = Path("/workspace/research-lab/batches")

REQUIRED = (
    "title",
    "date",
    "technique",
    "what_tested",
    "baseline",
    "result",
    "caveats",
    "plain_english",
)

SLUG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)$")


def load_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def as_records(data: object, source: Path) -> list[dict]:
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict) and isinstance(data.get("experiments"), list):
        rows = data["experiments"]
    elif isinstance(data, dict):
        rows = [data]
    else:
        raise ValueError(f"{source} is not a JSON object or array")
    records = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"{source} entry {index} is not an object")
        records.append(row)
    return records


def default_slug(path: Path, row: dict) -> str:
    stem = path.stem
    if SLUG_RE.match(stem) and "experiments" not in row:
        return stem
    date = str(row.get("date") or "").strip()
    title = re.sub(r"[^a-z0-9]+", "-", str(row.get("title") or "").lower()).strip("-")[:48]
    if date and title:
        return f"{date}-{title}"
    return stem


def find_chart(row: dict, batch_path: Path) -> Path | None:
    candidates: list[Path] = []
    listed = str(row.get("chart_path") or "").strip()
    if listed and not listed.startswith(("http://", "https://", "/")):
        candidates.append((batch_path.parent / listed).resolve())
        candidates.append((DEFAULT_BATCHES / listed).resolve())
    stem = batch_path.stem
    for folder in (batch_path.parent, DEFAULT_BATCHES):
        candidates.append(folder / f"{stem}.png")
        slug = str(row.get("slug") or "")
        if slug:
            candidates.append(folder / f"{slug}.png")
    seen: set[Path] = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        if candidate.is_file():
            return candidate
    return None


def import_file(path: Path, catalog: list[dict]) -> tuple[int, list[str]]:
    added = 0
    notes: list[str] = []
    try:
        records = as_records(load_json(path), path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return 0, [f"skip {path.name}: {exc}"]
    for row in records:
        missing = [name for name in REQUIRED if name == "result" and row.get("result") in (None, "", []) or (name != "result" and not str(row.get(name) or "").strip())]
        if missing:
            notes.append(f"skip {path.name}: missing {', '.join(missing)}")
            continue
        slug = str(row.get("slug") or default_slug(path, row))
        row = dict(row)
        row["slug"] = slug
        chart = find_chart(row, path)
        if chart:
            CHARTS.mkdir(parents=True, exist_ok=True)
            dest = CHARTS / f"{slug}{chart.suffix.lower()}"
            shutil.copy2(chart, dest)
            row["chart_path"] = f"/research-lab/charts/{dest.name}"
            notes.append(f"copied chart {chart.name} -> {dest.name}")
        elif row.get("chart_path") and str(row["chart_path"]).startswith(("/", "http://", "https://")):
            notes.append(f"kept chart_path for {slug}")
        else:
            row.pop("chart_path", None)
        catalog[:] = [item for item in catalog if item.get("slug") != slug]
        catalog.append(row)
        added += 1
        notes.append(f"imported {slug}")
    return added, notes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="Batch JSON files. Default: all files in the batches directory.")
    parser.add_argument("--batches", type=Path, default=DEFAULT_BATCHES, help="Directory of batch JSON files.")
    args = parser.parse_args()
    paths = [Path(item) for item in args.paths] if args.paths else sorted(args.batches.glob("*.json"))
    if not paths:
        print(f"No batch files found in {args.batches}. The catalog was left unchanged.")
        return 0
    if CATALOG.exists():
        payload = load_json(CATALOG)
        catalog = list(payload.get("experiments", [])) if isinstance(payload, dict) else []
    else:
        catalog = []
    added = 0
    for path in paths:
        count, notes = import_file(path, catalog)
        added += count
        for note in notes:
            print(note)
    catalog.sort(key=lambda row: (str(row.get("date") or ""), str(row.get("slug") or "")), reverse=True)
    CATALOG.parent.mkdir(parents=True, exist_ok=True)
    CATALOG.write_text(json.dumps({"experiments": catalog}, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(catalog)} experiment(s) to {CATALOG.relative_to(ROOT)} ({added} imported this run).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
