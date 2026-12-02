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


def has_required(row: dict, name: str) -> bool:
    value = row.get(name)
    if name == "result":
        return value not in (None, "", [])
    if isinstance(value, list):
        return any(str(item).strip() for item in value)
    return bool(str(value or "").strip())


def resolve_local_chart(listed: str, batch_path: Path) -> Path | None:
    listed = listed.strip()
    if not listed or listed.startswith(("http://", "https://")):
        return None
    path = Path(listed)
    candidates = [path] if path.is_absolute() else [
        (batch_path.parent / listed).resolve(),
        (DEFAULT_BATCHES / listed).resolve(),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def find_chart(row: dict, batch_path: Path) -> Path | None:
    listed = str(row.get("chart_path") or "").strip()
    found = resolve_local_chart(listed, batch_path) if listed else None
    if found:
        return found
    stem = batch_path.stem
    slug = str(row.get("slug") or "")
    for folder in (batch_path.parent, DEFAULT_BATCHES):
        for name in (f"{stem}.png", f"{slug}.png" if slug else ""):
            if name:
                candidate = folder / name
                if candidate.is_file():
                    return candidate
    return None


def copy_chart(source: Path, slug: str, label: str) -> str:
    CHARTS.mkdir(parents=True, exist_ok=True)
    dest = CHARTS / f"{slug}-{label}{source.suffix.lower()}"
    shutil.copy2(source, dest)
    return f"/research-lab/charts/{dest.name}"


def import_file(path: Path, catalog: list[dict]) -> tuple[int, list[str]]:
    added = 0
    notes: list[str] = []
    try:
        records = as_records(load_json(path), path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return 0, [f"skip {path.name}: {exc}"]
    for row in records:
        missing = [name for name in REQUIRED if not has_required(row, name)]
        if missing:
            notes.append(f"skip {path.name}: missing {', '.join(missing)}")
            continue
        slug = str(row.get("slug") or default_slug(path, row))
        row = dict(row)
        row["slug"] = slug
        row.pop("artifacts_dir", None)
        chart = find_chart(row, path)
        if chart:
            row["chart_path"] = copy_chart(chart, slug, chart.stem)
            notes.append(f"copied chart {chart.name} -> {Path(row['chart_path']).name}")
        elif row.get("chart_path") and str(row["chart_path"]).startswith(("http://", "https://", "/research-lab/")):
            notes.append(f"kept chart_path for {slug}")
        else:
            row.pop("chart_path", None)
        extras: list[str] = []
        for item in row.get("extra_charts") or []:
            if not isinstance(item, str):
                continue
            extra = resolve_local_chart(item, path)
            if extra:
                public = copy_chart(extra, slug, extra.stem)
                extras.append(public)
                notes.append(f"copied extra chart {extra.name} -> {Path(public).name}")
            elif item.startswith(("http://", "https://", "/research-lab/")):
                extras.append(item)
        if extras:
            row["extra_charts"] = extras
        else:
            row.pop("extra_charts", None)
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
