"""Ordering summary for the Matick stores.

What the data can and can't tell us:
  * Dealer websites show inventory, not sales. A VIN that was on a dealer's site last run and is
    gone this run "left stock": almost always a retail sale, sometimes a dealer trade or wholesale.
    We use that as the sales proxy.
  * Days supply = units on hand + in pipeline, divided by that daily left-stock rate.
  * Seasonality needs a year of weekly history. Until then the seasonal notes are general
    industry patterns (labelled as such), not something measured from these dealers.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from .model import AT_FACTORY, IN_STOCK
from .summary import SHEETS

MATICK = {"toyota": "Matick Toyota", "chevrolet": "Matick Chevrolet", "buick_gmc": "Matick Buick GMC"}
BRAND_NAMES = {"toyota": "Toyota", "chevrolet": "Chevrolet", "buick_gmc": "Buick GMC"}

TARGET_DAYS_MIN, TARGET_DAYS_MAX, TARGET_DAYS_DEFAULT = 30, 75, 60
MIN_DAYS_FOR_RATES = 6  # shorter gaps between runs give sell rates too noisy to order from
AGED_DAYS = 90
SIGNIFICANT_ABS, SIGNIFICANT_PCT = 5, 0.20

# General patterns for Michigan franchise dealers, by month. Not measured from this data.
SEASONAL_NOTES = {
    1: "January is usually the slowest month. Winter keeps AWD/4WD SUVs and pickups moving; sedans and EVs slow down.",
    2: "Tax-refund season starts. Entry models and used cars pick up through April.",
    3: "March is typically one of the strongest months of the year, driven by tax refunds and spring demand across all lines.",
    4: "Spring demand stays strong. Pickups and midsize SUVs lead.",
    5: "Memorial Day sales. Next-model-year units start arriving, so outgoing-year stock needs to clear.",
    6: "Model-year changeover is under way. Watch how much prior-model-year stock is left on the lot.",
    7: "Summer is steady. Retailers clear prior model years ahead of August/September.",
    8: "Model-year closeout. Incentives are heaviest on outgoing units.",
    9: "Labor Day sales end the closeout. New-model-year mix takes over.",
    10: "Fall demand is steady. Customers buy AWD/4WD ahead of winter.",
    11: "Holiday sales events start. Demand for AWD SUVs and 4WD trucks peaks as winter sets in.",
    12: "December is usually the second-strongest month: year-end sales, luxury and truck buyers, and fleet/business purchases for tax reasons. Order for January, which is typically slow.",
}


def parse_date(s) -> date | None:
    if not s:
        return None
    if isinstance(s, datetime):
        return s.date()
    if isinstance(s, date):
        return s
    s = str(s)[:10]
    for fmt in ("%Y/%m/%d", "%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


@dataclass
class LineStats:
    on_hand: int = 0          # new units at the store now, any status
    in_stock: int = 0         # of which on the lot
    pipeline: int = 0         # in transit / at factory
    aged: int = 0             # on the lot longer than AGED_DAYS
    prev: int | None = None   # units at last run
    left: int | None = None   # VINs that left stock since last run
    arrived: int | None = None
    days: int | None = None   # days between runs

    @property
    def daily_rate(self) -> float | None:
        if self.left is None or not self.days:
            return None
        return self.left / self.days

    @property
    def days_supply(self) -> float | None:
        r = self.daily_rate
        if r is None:
            return None
        return self.on_hand / r if r > 0 else float("inf")

    @property
    def turn(self) -> float | None:
        """Share of average inventory that left stock per 30 days."""
        if self.left is None or not self.days or self.prev is None:
            return None
        avg = (self.prev + self.on_hand) / 2
        return (self.left / avg) * (30 / self.days) if avg else None


def _add(a: LineStats, b: LineStats) -> None:
    a.on_hand += b.on_hand
    a.in_stock += b.in_stock
    a.pipeline += b.pipeline
    a.aged += b.aged
    if b.left is not None:
        a.prev = (a.prev or 0) + (b.prev or 0)
        a.left = (a.left or 0) + b.left
        a.arrived = (a.arrived or 0) + (b.arrived or 0)
        a.days = b.days if a.days is None else max(a.days, b.days)


def line_stats(vehicles, prev_rows, prev_date: str | None, run_date: str, lines: list[str]) -> dict[str, LineStats]:
    run_d = parse_date(run_date)
    days = (run_d - parse_date(prev_date)).days if prev_date else None
    now_new = [v for v in vehicles if v.at_this_store == "Yes" and v.condition == "New" and v.report_column in lines]
    now_all_vins = {v.vin for v in vehicles if v.at_this_store == "Yes"}
    out = {c: LineStats(days=days) for c in lines}
    for v in now_new:
        s = out[v.report_column]
        s.on_hand += 1
        if v.status == IN_STOCK:
            s.in_stock += 1
            since = parse_date(v.in_inventory_since)
            if since and (run_d - since).days > AGED_DAYS:
                s.aged += 1
        else:
            s.pipeline += 1
    if prev_rows is not None and days:
        prev_new = [r for r in prev_rows if r["condition"] == "New" and r["report_column"] in lines]
        prev_vins = {r["vin"] for r in prev_rows}
        for c in lines:
            out[c].prev, out[c].left, out[c].arrived = 0, 0, 0
        for r in prev_new:
            s = out[r["report_column"]]
            s.prev += 1
            # Units still being built often carry a placeholder VIN that changes when the real one
            # is assigned, so only units that had reached the dealer count as having left stock.
            if r["vin"] not in now_all_vins and r.get("status") != AT_FACTORY:
                s.left += 1
        for v in now_new:
            if v.vin not in prev_vins:
                out[v.report_column].arrived += 1
    return out


@dataclass
class BrandOrdering:
    brand: str
    matick_ok: bool
    prev_date: str | None
    rows: list[dict] = field(default_factory=list)
    trends: list[str] = field(default_factory=list)
    changes: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _model_lines(brand: str) -> list[str]:
    skip = {"Total New Available", "Used", "New In Stock Now", "All New"}
    return [h for h, _ in SHEETS[brand]["columns"] if h not in skip and not any(e in h for e in (" 2.7", " 5.3", " 6.2"))]


def _fmt_days(x) -> str:
    if x is None:
        return "n/a"
    if x == float("inf"):
        return "no sales"
    return f"{x:.0f}"


def build_brand(brand: str, results, prev_snap: dict, prev_counts: dict, run_date: str) -> BrandOrdering:
    lines = _model_lines(brand)
    matick_name = MATICK[brand]
    res = {r.dealer["name"]: r for r in results if r.dealer["brand"] == brand}
    m = res.get(matick_name)
    out = BrandOrdering(brand=brand, matick_ok=bool(m and m.ok), prev_date=None)
    if not out.matick_ok:
        out.notes.append(f"{matick_name} could not be read this run, so there is no ordering summary for it.")
        return out

    def stats_for(name):
        r = res[name]
        pdate, prows = prev_snap.get(name, (None, None))
        return line_stats(r.vehicles, prows, pdate, run_date, lines), pdate

    mstats, mprev = stats_for(matick_name)
    out.prev_date = mprev
    peer_tot = {c: LineStats() for c in lines}
    peer_stats = {}
    for name, r in res.items():
        if name == matick_name or not r.ok:
            continue
        st, _ = stats_for(name)
        peer_stats[name] = st
        for c in lines:
            _add(peer_tot[c], st[c])
    gap = mstats[lines[0]].days if lines else None
    have_sales = mprev is not None and gap is not None and gap >= MIN_DAYS_FOR_RATES and any(peer_tot[c].left is not None for c in lines)

    # Market heat ranking by peer turn
    turns = sorted((peer_tot[c].turn, c) for c in lines if peer_tot[c].turn is not None) if have_sales else []
    hot = {c for _, c in turns[-max(1, len(turns) // 3):]} if turns else set()
    cold = {c for _, c in turns[: max(1, len(turns) // 3)]} if turns else set()

    for c in lines:
        ms, ps = mstats[c], peer_tot[c]
        row = {
            "line": c, "on_hand": ms.on_hand, "in_stock": ms.in_stock, "pipeline": ms.pipeline, "aged": ms.aged,
            "left": ms.left, "days_supply": ms.days_supply, "peer_days_supply": ps.days_supply,
            "peer_turn": ps.turn, "matick_turn": ms.turn,
            "share_inv": (ms.on_hand / (ms.on_hand + ps.on_hand)) if (ms.on_hand + ps.on_hand) else None,
            "share_sold": (ms.left / (ms.left + ps.left)) if have_sales and ms.left is not None and ps.left is not None and (ms.left + ps.left) else None,
            "action": "", "suggested": None, "why": "",
        }
        if not have_sales:
            row["action"] = "Need 2nd week"
            row["why"] = "Sell rates need two runs at least a week apart."
            out.rows.append(row)
            continue
        target = TARGET_DAYS_DEFAULT
        if ps.days_supply not in (None, float("inf")):
            target = min(TARGET_DAYS_MAX, max(TARGET_DAYS_MIN, ps.days_supply))
        own = ms.daily_rate or 0.0
        rate, estimated = own, False
        if (ms.left or 0) < 3 and ps.turn:
            # Too few Matick units left stock to trust on their own: blend with the market's pace.
            market_implied = ps.turn * max((ms.on_hand + (ms.prev or ms.on_hand)) / 2, 1) / 30
            rate, estimated = (own + market_implied) / 2, True
        need = round(rate * target - ms.on_hand)
        ds = ms.on_hand / rate if rate > 0 else float("inf")
        aged_share = ms.aged / ms.in_stock if ms.in_stock else 0.0
        reasons = []
        if ps.turn is not None:
            reasons.append(f"market sells about {ps.turn:.0%} of its stock a month")
        reasons.append(f"Matick {_fmt_days(ds)} days supply vs market {_fmt_days(ps.days_supply)} (target {target:.0f})")
        if ms.aged:
            reasons.append(f"{ms.aged} of {ms.in_stock} on the lot over {AGED_DAYS} days")
        if estimated:
            n = ms.left or 0
            reasons.append(f"only {n} Matick unit{'' if n == 1 else 's'} left stock, so the rate is blended with the market's")
        if need > 0 and aged_share <= 0.4:
            row["action"], row["suggested"] = "Order more", need
        elif ds > target * 1.5:
            row["action"], row["suggested"] = "Hold / reduce", 0
        else:
            row["action"], row["suggested"] = "Maintain", 0
        if c in hot:
            reasons.insert(0, "one of the fastest-moving lines in the market")
        elif c in cold:
            reasons.insert(0, "one of the slowest-moving lines in the market")
        row["why"] = "; ".join(reasons)
        out.rows.append(row)

    # Trends
    if have_sales:
        for t, c in reversed(turns[-3:]):
            ms = mstats[c]
            line = f"{c}: other dealers are selling about {t:.0%} of their stock a month (measured over the last {peer_tot[c].days} days)"
            if ms.turn is not None:
                line += f"; Matick {ms.turn:.0%}"
                line += " (Matick is keeping pace)." if ms.turn >= t * 0.8 else " (Matick is selling it slower than the market)."
            out.trends.append(line)
        for t, c in turns[:2]:
            out.trends.append(f"{c} is the slowest mover at other dealers ({t:.0%} a month).")
        gaps = sorted((r for r in out.rows if r["share_inv"] is not None and r["share_sold"] is not None
                       and r["share_inv"] >= 0.05 and abs(r["share_inv"] - r["share_sold"]) >= 0.08),
                      key=lambda r: -abs(r["share_inv"] - r["share_sold"]))[:3]
        for r in gaps:
            si, ss = r["share_inv"], r["share_sold"]
            more = "more" if si > ss else "less"
            out.trends.append(f"{r['line']}: Matick holds {si:.0%} of the group's inventory but had {ss:.0%} of the units that left stock, so it is carrying {more} than its sales share.")
    else:
        if gap is not None and gap < MIN_DAYS_FOR_RATES:
            out.notes.append(f"The last snapshot is only {gap} days old, too short for reliable sell rates. This report shows inventory and aging only; order suggestions start with next week's run.")
        else:
            out.notes.append("Sell-rate trends start with the second weekly run. This week shows inventory only.")

    # Significant week-over-week changes at other dealers
    market_dir = {}
    for c in lines:
        tot_now = sum(peer_stats[n][c].on_hand for n in peer_stats)
        tot_prev = sum((prev_counts.get(n, (None, {}))[1].get(c) or 0) for n in peer_stats)
        market_dir[c] = tot_now - tot_prev
    for name, st in peer_stats.items():
        pdate, before = prev_counts.get(name, (None, {}))
        if not before:
            continue
        for c in lines:
            b, a = before.get(c), st[c].on_hand
            if b is None:
                continue
            d = a - b
            pct = d / b if b else (1.0 if a else 0.0)
            if abs(d) >= SIGNIFICANT_ABS and abs(pct) >= SIGNIFICANT_PCT:
                aligns, why = False, ""
                if d < 0 and c in hot:
                    aligns, why = True, "drawdown on a fast-moving line"
                elif d > 0 and c in hot:
                    aligns, why = True, "restocking a fast-moving line"
                elif d > 0 and c in cold:
                    aligns, why = True, "building stock on a slow line, so expect discounting"
                elif market_dir.get(c) and (d > 0) == (market_dir[c] > 0):
                    aligns, why = True, "same direction as the market"
                out.changes.append({"dealer": res[name].dealer["label"], "line": c, "before": b, "after": a,
                                    "change": d, "pct": pct, "since": pdate, "aligns": aligns, "why": why})
    out.changes.sort(key=lambda x: (not x["aligns"], -abs(x["change"])))
    return out


def build(results, prev_snap: dict, prev_counts: dict, run_date: str) -> list[BrandOrdering]:
    return [build_brand(b, results, prev_snap, prev_counts, run_date) for b in ("toyota", "chevrolet", "buick_gmc")]


def seasonal_note(run_date: str) -> str:
    return SEASONAL_NOTES[parse_date(run_date).month]


def to_text(orders: list[BrandOrdering], run_date: str) -> str:
    """Plain-text version for the email body."""
    out = [f"MATICK ORDERING SUMMARY - week of {run_date}", "",
           "Season (general pattern, not measured from this data): " + seasonal_note(run_date), ""]
    for o in orders:
        out.append(f"== {MATICK[o.brand]} ==")
        out.extend(o.notes)
        acts = [r for r in o.rows if r["action"] in ("Order more", "Hold / reduce")]
        for r in acts:
            q = f" ~{r['suggested']} units" if r["action"] == "Order more" else ""
            out.append(f"- {r['action']}{q}: {r['line']} ({r['why']})")
        if not acts and o.rows and o.rows[0]["action"] != "Need 2nd week":
            out.append("- No line needs a change this week.")
        if o.rows and o.rows[0]["action"] == "Need 2nd week":
            out.append("New inventory by line (on hand / on lot / in transit or at factory / on lot over 90 days):")
            for r in o.rows:
                out.append(f"  {r['line']}: {r['on_hand']} / {r['in_stock']} / {r['pipeline']} / {r['aged']}")
        if o.trends:
            out.append("Trends:")
            out.extend(f"  * {t}" for t in o.trends)
        big = [c for c in o.changes if c["aligns"]][:6]
        if big:
            out.append("Notable changes at other dealers:")
            for c in big:
                out.append(f"  * {c['dealer']} {c['line']}: {c['before']} -> {c['after']} ({c['change']:+d}), {c['why']}")
        out.append("")
    return "\n".join(out)
