"""Weekly counts history (history/counts/YYYY-MM-DD.json) used for week-over-week change.

File shape: {dealer name: {column header: count or null}}. A dealer that failed in a run is
simply absent from that run's file, so the next run compares against its last good run.
"""
from __future__ import annotations

import json
from pathlib import Path


MIN_GAP_DAYS = 6  # compare with a run about a week old, not an extra test run from a few days ago


def _gap(a: str, b: str) -> int:
    from datetime import date
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def save(dirpath: Path, run_date: str, counts: dict) -> Path:
    dirpath.mkdir(parents=True, exist_ok=True)
    p = dirpath / f"{run_date}.json"
    p.write_text(json.dumps(counts, indent=1, sort_keys=True))
    return p


def previous(dirpath: Path, run_date: str, min_days: int = MIN_GAP_DAYS) -> dict[str, tuple[str, dict]]:
    """For each dealer, the counts to compare with: {dealer: (date, counts)}.
    That is its most recent good run at least min_days before run_date, or, if it has none,
    its most recent good run before run_date."""
    out: dict[str, tuple[str, dict]] = {}
    recent: dict[str, tuple[str, dict]] = {}
    if not dirpath.exists():
        return out
    for p in sorted((p for p in dirpath.glob("*.json") if p.stem < run_date), reverse=True):
        for dealer, counts in json.loads(p.read_text()).items():
            recent.setdefault(dealer, (p.stem, counts))
            if _gap(p.stem, run_date) >= min_days:
                out.setdefault(dealer, (p.stem, counts))
    for dealer, v in recent.items():
        out.setdefault(dealer, v)
    return out
