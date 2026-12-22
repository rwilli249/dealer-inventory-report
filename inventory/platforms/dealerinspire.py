"""Dealer Inspire sites (/new-vehicles/, /used-vehicles/, paged with ?_p=N).

Each result card carries a data-vehicle JSON attribute (vin, stock, type, year, make, model,
trim, colors, price, msrp, date in stock, location). We read those cards page by page, the
way a visitor would. These sites sit behind Cloudflare, so they need a real browser window.
Cards do not include the engine, so pickup engine groups are blank for these dealers.
"""
from __future__ import annotations

from ..browser import goto
from ..model import AT_FACTORY, IN_STOCK, IN_TRANSIT, NOT_SHOWN, Vehicle, money, to_int

JS = r"""
() => [...document.querySelectorAll('[data-vehicle]')].map(el => {
  let d = {}; try { d = JSON.parse(el.getAttribute('data-vehicle')); } catch (e) {}
  const a = el.querySelector('a[href*="/inventory/"]') || el.querySelector('a[href]');
  return {d, text: (el.innerText || '').slice(0, 400), href: a ? a.href : null};
})
"""


def _status(text: str, cond: str) -> str:
    t = text.lower()
    if "in transit" in t:
        return IN_TRANSIT
    if "in production" in t or "at factory" in t or "build" in t:
        return AT_FACTORY
    if "in stock" in t:
        return IN_STOCK
    return NOT_SHOWN


def to_vehicle(c: dict) -> Vehicle:
    d = c.get("d") or {}
    t = (d.get("type") or "").lower()
    cond = "New" if t == "new" else "CPO" if "cert" in t or "cpo" in t else "Used"
    return Vehicle(
        listed_at=d.get("location") or "",
        condition=cond,
        status=_status(c.get("text") or "", cond),
        year=to_int(d.get("year")),
        make=d.get("make") or "",
        model=d.get("model") or "",
        trim=d.get("trim") or "",
        vin=(d.get("vin") or "").upper(),
        stock=d.get("stock"),
        msrp=money(d.get("msrp")) if cond == "New" else None,
        advertised_price=money(d.get("price")),
        mileage=to_int(d.get("miles") or d.get("mileage") or d.get("odometer")),
        exterior=d.get("exterior_color"),
        interior=d.get("interior_color"),
        fuel=d.get("fueltype"),
        in_inventory_since=(d.get("date_in_stock") or "")[:10] or None,
        listing_url=c.get("href"),
    )


def _no_cards(page) -> str:
    title = page.title() or ""
    try:
        body = " ".join((page.inner_text("body") or "").split())[:200]
    except Exception:
        body = ""
    return f"no vehicle cards on {page.url} after 30s (title: '{title}'; page text: '{body}')"


def scrape(page, dealer: dict) -> list[Vehicle]:
    site = dealer["site"].rstrip("/")
    out: dict[str, Vehicle] = {}
    problems: list[str] = []
    for path in ("/new-vehicles/", "/used-vehicles/"):
        empty_pages = 0
        for p in range(1, 400):
            goto(page, f"{site}{path}?_p={p}")
            try:
                page.wait_for_selector("[data-vehicle]", timeout=30000 if p == 1 else 15000)
            except Exception:
                if p == 1:  # remember what the page showed, so a failed run can be diagnosed
                    problems.append(_no_cards(page))
                break
            added = 0
            for c in page.evaluate(JS):
                v = to_vehicle(c)
                if v.vin and v.vin not in out:
                    out[v.vin] = v
                    added += 1
            empty_pages = empty_pages + 1 if added == 0 else 0
            if empty_pages >= 2:
                break
    if not out and problems:
        raise RuntimeError("; ".join(problems))
    return list(out.values())
