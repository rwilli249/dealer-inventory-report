"""Weekly vehicle-list snapshots (history/vehicles/YYYY-MM-DD.csv.gz).

Only units at the dealer's own store are kept, with the few columns the ordering summary needs.
Comparing two snapshots tells us which VINs left each dealer's site between runs; that is our
proxy for units sold (it also catches dealer trades and wholesale, so treat it as "left stock").
"""
from __future__ import annotations

import csv
import gzip
from pathlib import Path


MIN_GAP_DAYS = 6  # compare with a run about a week old, not an extra test run from a few days ago


def _gap(a: str, b: str) -> int:
    from datetime import date
    return (date.fromisoformat(b) - date.fromisoformat(a)).days

COLS = ["dealer", "condition", "vin", "make", "model", "report_column", "engine_group", "status", "in_inventory_since"]


def save(dirpath: Path, run_date: str, results) -> Path:
    dirpath.mkdir(parents=True, exist_ok=True)
    p = dirpath / f"{run_date}.csv.gz"
    with gzip.open(p, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for r in results:
            if not r.ok:
                continue
            for v in r.vehicles:
                if v.at_this_store == "Yes" and v.vin:
                    w.writerow([getattr(v, c) if c != "dealer" else r.dealer["name"] for c in COLS])
    return p


def load(path: Path) -> dict[str, list[dict]]:
    by: dict[str, list[dict]] = {}
    with gzip.open(path, "rt", newline="") as f:
        for row in csv.DictReader(f):
            by.setdefault(row["dealer"], []).append({k: (v or None) for k, v in row.items()})
    return by


def previous(dirpath: Path, run_date: str, max_files: int = 4,
             min_days: int = MIN_GAP_DAYS) -> dict[str, tuple[str, list[dict]]]:
    """For each dealer, the snapshot to compare with: {dealer: (date, rows)}.
    That is its most recent snapshot at least min_days before run_date (so an extra test run a
    few days earlier doesn't hold back sell rates), or else its most recent one. Looks back at
    most max_files runs so a long-failed dealer isn't compared with stale data."""
    out: dict[str, tuple[str, list[dict]]] = {}
    recent: dict[str, tuple[str, list[dict]]] = {}
    if not dirpath.exists():
        return out
    older = sorted((p for p in dirpath.glob("*.csv.gz") if p.name[:10] < run_date), reverse=True)[:max_files]
    for p in older:
        d = p.name[:10]
        for dealer, rows in load(p).items():
            recent.setdefault(dealer, (d, rows))
            if _gap(d, run_date) >= min_days:
                out.setdefault(dealer, (d, rows))
    for dealer, v in recent.items():
        out.setdefault(dealer, v)
    return out
