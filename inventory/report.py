"""Write the weekly workbook: three brand summaries, a run log, one tab per dealer, All Vehicles."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .model import COLUMNS, to_row
from .summary import COMMON_NOTES, SHEETS, counts_for

BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14)
HEADER_FILL = PatternFill("solid", fgColor="FFD9E1F2")
FAIL_FILL = PatternFill("solid", fgColor="FFF4CCCC")
GREEN = PatternFill("solid", fgColor="FFD9EAD3", bgColor="FFD9EAD3")
RED = PatternFill("solid", fgColor="FFF4CCCC", bgColor="FFF4CCCC")
YELLOW = PatternFill("solid", fgColor="FFFFF2CC", bgColor="FFFFF2CC")

def _fmt_date(d: str) -> str:
    y, m, dd = (int(x) for x in d.split("-"))
    return f"{date(y, m, dd):%B} {dd}, {y}"

def _summary_sheet(wb, brand: str, results, prev: dict, run_date: str):
    spec = SHEETS[brand]
    ws = wb.create_sheet(spec["title"])
    headers = [h for h, _ in spec["columns"]]
    ncol = len(headers)
    ws.cell(1, 2, f"{spec['heading']} — As of {_fmt_date(run_date)}").font = TITLE
    ws.cell(2, 2, "Dealer").font = BOLD
    for j, h in enumerate(headers):
        c = ws.cell(2, 3 + j, h)
        c.font = BOLD
        c.fill = HEADER_FILL
        c.alignment = Alignment(wrap_text=True, horizontal="center")
    row = 3
    delta_rows = []
    mine = [r for r in results if r.dealer["brand"] == brand]
    for r in mine:
        name = r.dealer["name"]
        ws.cell(row, 2, r.dealer["label"]).font = BOLD
        if r.ok:
            counts = counts_for(brand, r.vehicles, r.dealer["platform"])
            before = prev.get(name, (None, {}))[1]
            for j, h in enumerate(headers):
                ws.cell(row, 3 + j, counts[h])
                b = before.get(h)
                if counts[h] is not None and b is not None:
                    ws.cell(row + 1, 3 + j, counts[h] - b)
            delta_rows.append(row + 1)
        else:
            for j in range(ncol):
                c = ws.cell(row, 3 + j, "FAILED")
                c.fill = FAIL_FILL
        row += 2

    # Previous-run block
    row += 2
    ws.cell(row, 2, "Previous run (the change rows above compare against these)").font = BOLD
    row += 1
    ws.cell(row, 2, "Dealer").font = BOLD
    for j, h in enumerate(headers):
        ws.cell(row, 3 + j, h).font = BOLD
    ws.cell(row, 3 + ncol, "As of").font = BOLD
    row += 1
    for r in mine:
        d, before = prev.get(r.dealer["name"], (None, {}))
        ws.cell(row, 2, r.dealer["label"])
        for j, h in enumerate(headers):
            ws.cell(row, 3 + j, before.get(h) if before.get(h) is not None else ("N/A" if d else None))
        ws.cell(row, 3 + ncol, d or "no earlier run")
        row += 1

    row += 1
    for note in spec["notes"] + COMMON_NOTES:
        ws.cell(row, 2, note)
        row += 1
    ws.cell(row, 2, f"* Pulled from each dealer's own website on {_fmt_date(run_date)}. Each dealer tab is the full vehicle list for that store.")

    last = get_column_letter(2 + ncol)
    for dr in delta_rows:
        rng = f"C{dr}:{last}{dr}"
        ws.conditional_formatting.add(rng, CellIsRule(operator="greaterThan", formula=["0"], fill=GREEN))
        ws.conditional_formatting.add(rng, CellIsRule(operator="lessThan", formula=["0"], fill=RED))
        ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=["0"], fill=YELLOW))
    ws.column_dimensions["B"].width = 26
    for j in range(ncol + 1):
        ws.column_dimensions[get_column_letter(3 + j)].width = 12
    ws.row_dimensions[2].height = 32
    ws.freeze_panes = "C3"

def _vehicle_sheet(wb, title: str, vehicles):
    ws = wb.create_sheet(title[:31])
    ws.append(COLUMNS)
    for c in ws[1]:
        c.font = BOLD
        c.fill = HEADER_FILL
    for v in vehicles:
        ws.append(to_row(v))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for j, w in enumerate([24, 16, 8, 9, 22, 6, 10, 20, 20, 16, 8, 20, 12, 10, 10, 9, 22, 22, 26, 22, 14, 12, 40], 1):
        ws.column_dimensions[get_column_letter(j)].width = w

def _run_log(wb, results, run_date: str):
    ws = wb.create_sheet("Run Log")
    ws.append(["Dealer", "Platform", "Website", "Result", "Vehicles", "New", "Used/CPO", "Seconds", "Notes"])
    for c in ws[1]:
        c.font = BOLD
        c.fill = HEADER_FILL
    for r in results:
        mine = [v for v in r.vehicles if v.at_this_store == "Yes"]
        ws.append([
            r.dealer["name"], r.dealer["platform"], r.dealer["site"], "OK" if r.ok else "FAILED",
            len(r.vehicles) if r.ok else None,
            sum(v.condition == "New" for v in mine) if r.ok else None,
            sum(v.condition != "New" for v in mine) if r.ok else None,
            r.seconds, r.error,
        ])
        if not r.ok:
            ws.cell(ws.max_row, 4).fill = FAIL_FILL
    for j, w in enumerate([28, 14, 40, 9, 9, 7, 9, 8, 90], 1):
        ws.column_dimensions[get_column_letter(j)].width = w

def counts_snapshot(results) -> dict:
    """{dealer: counts} for successful dealers that appear on a summary sheet."""
    out = {}
    for r in results:
        if r.ok and r.dealer["brand"] in SHEETS:
            out[r.dealer["name"]] = counts_for(r.dealer["brand"], r.vehicles, r.dealer["platform"])
    return out

def write(results, prev: dict, run_date: str, out_path: Path) -> Path:
    wb = Workbook()
    wb.remove(wb.active)
    for brand in ("toyota", "chevrolet", "buick_gmc"):
        _summary_sheet(wb, brand, results, prev, run_date)
    _run_log(wb, results, run_date)
    all_rows = []
    for r in results:
        if r.ok:
            _vehicle_sheet(wb, r.dealer["name"], r.vehicles)
            all_rows.extend(r.vehicles)
    _vehicle_sheet(wb, "All Vehicles", all_rows)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return out_path
