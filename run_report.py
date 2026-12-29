"""Weekly dealer inventory report.

  python run_report.py                      # scrape every dealer, write the workbook
  python run_report.py --only "Fox Toyota"  # one or more dealers (repeat --only)
  python run_report.py --send-email         # also email it, if dealers.yaml turns email on
  python run_report.py --from-workbook FILE # rebuild a report from an earlier workbook (no scraping)
"""
from __future__ import annotations

import argparse
import csv
import gzip
import sys
from datetime import date
from pathlib import Path

import yaml

from inventory import history, mailer, ordering, pc_readings, report, snapshots
from inventory.classify import classify
from inventory.model import COLUMNS, from_row, to_row
from inventory.scrape import DealerResult

ROOT = Path(__file__).resolve().parent


def load_config(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def results_from_workbook(path: Path, dealers: list[dict]) -> list[DealerResult]:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True)
    ws = wb["All Vehicles"]
    by: dict[str, list] = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row or not row[0]:
            continue
        v = from_row(list(row[: len(COLUMNS)]))
        classify(v)
        by.setdefault(v.dealer, []).append(v)
    return [DealerResult(dealer=d, vehicles=by.get(d["name"], []), ok=d["name"] in by,
                         error=None if d["name"] in by else "not in workbook") for d in dealers]


def text_summary(results, run_date: str) -> str:
    ok = [r for r in results if r.ok]
    bad = [r for r in results if not r.ok]
    lines = [f"Dealer inventory report for {run_date}.", "",
             f"{len(ok)} of {len(results)} dealers read successfully."]
    if bad:
        lines.append("Not read this week: " + ", ".join(r.dealer["name"] for r in bad) + ".")
    lines.append("The attached workbook has the summaries, a run log, and every vehicle by dealer.")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(ROOT / "dealers.yaml"))
    ap.add_argument("--only", action="append", help="dealer name (repeatable)")
    ap.add_argument("--date", default=date.today().isoformat(), help="run date, YYYY-MM-DD")
    ap.add_argument("--out-dir", default=str(ROOT / "reports"))
    ap.add_argument("--history-dir", default=str(ROOT / "history" / "counts"))
    ap.add_argument("--snapshot-dir", default=str(ROOT / "history" / "vehicles"))
    ap.add_argument("--headless", action="store_true", help="hide the browser (Cloudflare sites may then block)")
    ap.add_argument("--channel", default=None, help="browser to use: msedge, chrome, or omit for Playwright Chromium")
    ap.add_argument("--from-workbook", help="build the report from an existing workbook's 'All Vehicles' sheet")
    ap.add_argument("--send-email", action="store_true")
    ap.add_argument("--no-history", action="store_true", help="do not save this run's counts")
    ap.add_argument("--pc-reading", action="store_true",
                    help="read only the pc_dealers from dealers.yaml and save them to pc-readings/ (Windows PC)")
    ap.add_argument("--pc-readings-dir", default=str(ROOT / "pc-readings"))
    args = ap.parse_args(argv)

    cfg = load_config(Path(args.config))
    dealers = cfg["dealers"]
    if args.pc_reading:
        wanted = {n.lower() for n in (cfg.get("pc_dealers") or [])}
        dealers = [d for d in dealers if d["name"].lower() in wanted]
        if not dealers:
            print("No pc_dealers listed in dealers.yaml", file=sys.stderr)
            return 2
        from inventory.scrape import run
        ok = 0
        for r in run(dealers, headless=args.headless, channel=args.channel):
            if r.ok and r.vehicles:
                p = pc_readings.save(Path(args.pc_readings_dir), args.date, r.dealer["name"], r.vehicles)
                print(f"Saved {len(r.vehicles)} vehicles for {r.dealer['name']} to {p}")
                ok += 1
            else:
                print(f"{r.dealer['name']} not read: {r.error}")
        return 0 if ok else 1
    if args.only:
        wanted = {n.lower() for n in args.only}
        dealers = [d for d in dealers if d["name"].lower() in wanted]
        if not dealers:
            print("No dealer matched --only", file=sys.stderr)
            return 2

    if args.from_workbook:
        results = results_from_workbook(Path(args.from_workbook), dealers)
    else:
        from inventory.scrape import run
        results = run(dealers, headless=args.headless, channel=args.channel)
        pc_readings.fill_failed(results, Path(args.pc_readings_dir), args.date)

    hist = Path(args.history_dir)
    prev = history.previous(hist, args.date)
    snaps = Path(args.snapshot_dir)
    orders = ordering.build(results, snapshots.previous(snaps, args.date), prev, args.date)
    out = Path(args.out_dir) / f"Dealer Inventory Report {args.date}.xlsx"
    report.write(results, prev, args.date, out, orders)
    order_text = ordering.to_text(orders, args.date)
    (Path(args.out_dir) / f"Matick Ordering Summary {args.date}.txt").write_text(order_text)
    print(f"Wrote {out}")

    vehicles_csv = Path(args.out_dir) / f"vehicles-{args.date}.csv.gz"
    with gzip.open(vehicles_csv, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for r in results:
            for v in r.vehicles:
                w.writerow(to_row(v))

    if not args.no_history and not args.only:
        history.save(hist, args.date, report.counts_snapshot(results))
        snapshots.save(snaps, args.date, results)

    summary = text_summary(results, args.date) + "\n\n" + order_text
    print(summary)
    if args.send_email:
        mailer.send(cfg, out, args.date, summary)
    failed = [r for r in results if not r.ok]
    return 1 if len(failed) == len(results) else 0


if __name__ == "__main__":
    sys.exit(main())
