"""Print a data-quality summary of a report workbook (used in CI logs)."""
import collections
import sys

from openpyxl import load_workbook

wb = load_workbook(sys.argv[1], read_only=True)
print("== Run Log")
for r in wb["Run Log"].iter_rows(values_only=True):
    print("  ", r[:9])
print("== Units by dealer / at store / condition / status")
c = collections.Counter()
blank = collections.Counter()
total = collections.Counter()
for r in wb["All Vehicles"].iter_rows(min_row=2, values_only=True):
    c[(r[0], r[2], r[3], r[4])] += 1
    total[r[0]] += 1
    for name, i in (("year", 5), ("model", 7), ("report_col", 9), ("stock", 12), ("msrp", 13), ("price", 14),
                    ("miles", 15), ("ext", 16), ("engine", 18), ("since", 21), ("url", 22)):
        if r[i] in (None, ""):
            blank[(r[0], name)] += 1
for k, v in sorted(c.items(), key=str):
    print("  ", k, v)
print("== Fields blank on more than 25% of a dealer's rows")
for (d, f), v in sorted(blank.items()):
    if v > 0.25 * total[d]:
        print(f"   {d}: {f} blank on {v} of {total[d]}")
for s in ("Matick Ordering", "Toyota Summary", "Chevrolet Summary", "Buick GMC Summary"):
    if s in wb.sheetnames:
        print("==", s)
        for r in wb[s].iter_rows(max_row=40, values_only=True):
            if any(x is not None for x in r):
                print("  ", [x for x in r if x is not None][:16])
