"""Weekly counts history (history/counts/YYYY-MM-DD.json) used for week-over-week change.

File shape: {dealer name: {column header: count or null}}. A dealer that failed in a run is
simply absent from that run's file, so the next run compares against its last good run.
"""
from __future__ import annotations

import json
from pathlib import Path


def save(dirpath: Path, run_date: str, counts: dict) -> Path:
    dirpath.mkdir(parents=True, exist_ok=True)
    p = dirpath / f"{run_date}.json"
    p.write_text(json.dumps(counts, indent=1, sort_keys=True))
    return p


def previous(dirpath: Path, run_date: str) -> dict[str, tuple[str, dict]]:
    """For each dealer, its most recent counts strictly before run_date: {dealer: (date, counts)}."""
    out: dict[str, tuple[str, dict]] = {}
    if not dirpath.exists():
        return out
    for p in sorted((p for p in dirpath.glob("*.json") if p.stem < run_date), reverse=True):
        for dealer, counts in json.loads(p.read_text()).items():
            out.setdefault(dealer, (p.stem, counts))
    return out
