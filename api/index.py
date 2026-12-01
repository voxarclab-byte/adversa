"""Vercel Python entry. The console is a static Vite build; this is the API."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT / "services"))

from redteam.main import app  # noqa: E402

__all__ = ["app"]
