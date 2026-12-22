"""Dealer.com sites (VDP URLs end in -<32 hex>.htm).

The listing page loads from POST /api/widget/ws-inv-data/getInventory. That endpoint
returns the site's whole inventory (new and used) in pages of up to 48.
"""
from __future__ import annotations

from datetime import datetime

from ..browser import goto
from ..model import AT_FACTORY, IN_STOCK, IN_TRANSIT, NOT_SHOWN, Vehicle, money, to_int

JS = r"""
async (alias) => {
  const siteId = window.DDC && DDC.siteSettings && DDC.siteSettings.siteId;
  if (!siteId) throw new Error('Dealer.com siteId not found on ' + location.href);
  const pageId = (DDC.dataLayer && DDC.dataLayer.page && DDC.dataLayer.page.pageInfo && DDC.dataLayer.page.pageInfo.pageId) || 'INDEX';
  const out = []; let start = 0, total = 1, guard = 0;
  while (start < total && guard++ < 300) {
    const body = {siteId, locale: 'en_US', device: 'DESKTOP', pageAlias: alias, pageId,
                  widgetName: 'ws-inv-data', inventoryParameters: {start: [String(start)]}, includePricing: true};
    const r = await fetch('/api/widget/ws-inv-data/getInventory', {method: 'POST', credentials: 'include',
                  headers: {'content-type': 'application/json'}, body: JSON.stringify(body)});
    if (!r.ok) throw new Error('Dealer.com API ' + r.status);
    const j = await r.json();
    total = j.pageInfo.totalCount;
    const inv = j.inventory || [];
    if (!inv.length) break;
    for (const v of inv) {
      const attrs = {}; for (const a of (v.attributes || [])) attrs[a.name] = a.value;
      const track = {}; for (const a of (v.trackingAttributes || [])) track[a.name] = a.value;
      out.push({vin: v.vin, type: v.type, certified: v.certified, status: v.status, year: v.year, make: v.make,
        model: v.model, trim: v.trim, stock: v.stockNumber || attrs.stockNumber, pricing: v.trackingPricing || {},
        attrs, track, fuel: v.fuelType, since: v.inventoryDate, link: v.link, account: v.accountId});
    }
    start += j.pageInfo.pageSize || inv.length;
  }
  return out;
}
"""

_STATUS = {
    "live": IN_STOCK,
    "in_transit": IN_TRANSIT,
    "in_transit_at_factory": AT_FACTORY,
    "in_production": AT_FACTORY,
    "ordered": AT_FACTORY,
}


def _date(s: str | None) -> str | None:
    if not s:
        return None
    for fmt in ("%b %d, %Y", "%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).strftime("%m/%d/%Y")
        except ValueError:
            pass
    return s


def to_vehicle(c: dict, site: str) -> Vehicle:
    if c.get("type") == "new":
        cond = "New"
    elif c.get("certified"):
        cond = "CPO"
    else:
        cond = "Used"
    attrs, track, pricing = c.get("attrs") or {}, c.get("track") or {}, c.get("pricing") or {}
    status = _STATUS.get((c.get("status") or "").lower(), NOT_SHOWN)
    if cond != "New" and status == NOT_SHOWN:
        status = IN_STOCK
    engine = attrs.get("engine")
    if track.get("engine") and track.get("engine") not in (engine or ""):
        engine = " ".join(x for x in (engine or track.get("engineSize"), track.get("engine")) if x)
    link = c.get("link") or ""
    return Vehicle(
        condition=cond,
        status=status,
        year=to_int(c.get("year")),
        make=c.get("make") or "",
        model=c.get("model") or "",
        trim=c.get("trim") or "",
        vin=(c.get("vin") or "").upper(),
        stock=c.get("stock"),
        msrp=money(pricing.get("msrp")) if cond == "New" else None,
        advertised_price=money(pricing.get("internetPrice")) or money(pricing.get("askingPrice")),
        mileage=to_int(track.get("odometer") or attrs.get("odometer")),
        exterior=attrs.get("exteriorColor") or track.get("exteriorColor"),
        interior=attrs.get("interiorColor") or track.get("interiorColor"),
        engine=engine,
        transmission=attrs.get("transmission") or track.get("transmission"),
        fuel=c.get("fuel") or track.get("fuelType"),
        in_inventory_since=_date(c.get("since")),
        listing_url=(site + link) if link.startswith("/") else link or None,
    )


def _wait_for_site_settings(page, timeout_s: int = 30) -> None:
    """The page is opened at DOMContentLoaded, before Dealer.com's scripts have always set
    window.DDC. Wait for the siteId instead of reading it straight away."""
    try:
        page.wait_for_function(
            "() => window.DDC && DDC.siteSettings && DDC.siteSettings.siteId",
            timeout=timeout_s * 1000)
    except Exception as e:  # report what the page showed, so the run log explains it
        title = page.title() or ""
        raise RuntimeError(
            f"Dealer.com siteId did not appear within {timeout_s}s on {page.url} (title: '{title}')") from e


def scrape(page, dealer: dict) -> list[Vehicle]:
    site = dealer["site"].rstrip("/")
    goto(page, site + "/new-inventory/index.htm")
    _wait_for_site_settings(page)
    out: dict[str, Vehicle] = {}
    for alias in ("INVENTORY_LISTING_DEFAULT_AUTO_ALL", "INVENTORY_LISTING_DEFAULT_AUTO_NEW",
                  "INVENTORY_LISTING_DEFAULT_AUTO_USED"):
        for c in page.evaluate(JS, alias):
            v = to_vehicle(c, site)
            out.setdefault(v.vin, v)
    for v in out.values():
        v.listed_at = dealer.get("store") or ""
    return list(out.values())
