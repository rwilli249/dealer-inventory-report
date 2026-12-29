"""Readings taken on the Windows PC for dealers whose sites block GitHub's servers.

The PC reads only the dealers listed under pc_dealers in dealers.yaml (scripts/run_pc_reading.ps1,
scheduled by scripts/install_pc_reading_task.ps1) and pushes them to pc-readings/DATE/<dealer>.csv.gz.
The GitHub run uses a reading only for a dealer it could not read itself, and only if the reading
is at most MAX_AGE_DAYS old.
"""
from __future__ import annotations

import csv
import gzip
import re
from datetime import date
from pathlib import Path

from .classify import classify
from .model import COLUMNS, Vehicle, from_row, to_row

MAX_AGE_DAYS = 2


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def save(dirpath: Path, run_date: str, dealer_name: str, vehicles: list[Vehicle]) -> Path:
    p = Path(dirpath) / run_date / f"{_slug(dealer_name)}.csv.gz"
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for v in vehicles:
            w.writerow(to_row(v))
    return p


def latest(dirpath: Path, run_date: str, dealer_name: str, max_age_days: int = MAX_AGE_DAYS):
    """(reading date, vehicles) for the newest reading on or before run_date and recent enough, else None."""
    dirpath = Path(dirpath)
    if not dirpath.exists():
        return None
    run = date.fromisoformat(run_date)
    for day in sorted((p.name for p in dirpath.iterdir() if p.is_dir()), reverse=True):
        try:
            age = (run - date.fromisoformat(day)).days
        except ValueError:
            continue
        if age < 0:
            continue
        if age > max_age_days:
            return None
        f = dirpath / day / f"{_slug(dealer_name)}.csv.gz"
        if f.exists():
            with gzip.open(f, "rt", newline="") as fh:
                rows = list(csv.reader(fh))[1:]
            vehicles = [from_row(r) for r in rows if r]
            for v in vehicles:
                classify(v)
            return day, vehicles
    return None


def fill_failed(results, dirpath: Path, run_date: str, log=print) -> int:
    """Replace each failed dealer's result with a recent PC reading, if there is one."""
    used = 0
    for r in results:
        if r.ok:
            continue
        got = latest(dirpath, run_date, r.dealer["name"])
        if not got:
            continue
        day, vehicles = got
        if not vehicles:
            continue
        r.vehicles, r.ok = vehicles, True
        r.error = f"read on the Windows PC on {day} (the site blocked GitHub: {r.error})"
        log(f"[{r.dealer['name']}] using the PC reading from {day}: {len(vehicles)} vehicles")
        used += 1
    return used
