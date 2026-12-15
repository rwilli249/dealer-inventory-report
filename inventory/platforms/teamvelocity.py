"""Team Velocity "Apollo" sites (VDP URLs look like /viewdetails/new/<vin>/...).

The listing page has no paged JSON we can rely on, so we take the VIN list from the site's
own /inventoryvdpsitemap.xml and read each vehicle from /api/Inventory/vehicle, the call
the vehicle detail page makes. These sites do not show in-stock vs in-transit.
"""
from __future__ import annotations

from ..browser import goto
from ..model import NOT_SHOWN, Vehicle, money, to_int

JS = r"""
async () => {
  const accountId = window.accountId || window.vdpAccountId;
  const xml = await fetch('/inventoryvdpsitemap.xml', {credentials: 'include'}).then(r => r.text());
  const locs = [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1])
     .map(u => { const m = u.match(/\/viewdetails\/(new|used|cpo|certified)\/([a-z0-9]{17})\//i); return m ? {kind: m[1].toLowerCase(), vin: m[2].toUpperCase(), url: u} : null; })
     .filter(Boolean);
  const out = []; let i = 0;
  async function worker() {
    while (i < locs.length) {
      const l = locs[i++];
      try {
        const q = new URLSearchParams({source: 'websites', vin: l.vin}); if (accountId) q.set('accountid', accountId);
        const d = await fetch('/api/Inventory/vehicle?' + q, {credentials: 'include'}).then(r => r.json());
        out.push({...l, d: {stock: d.stock, year: d.year, make: d.make, model: d.model, trim: d.trim,
          msrp: d.msrp, price: d.internet_Price || d.sellingPrice, miles: d.miles, ext: d.exteriorColor,
          int: d.interiorColor, engine: d.engine_Description, trans: d.transmission, fuel: d.fuel_Type,
          since: d.dateInStock, certified: d.certified}});
      } catch (e) { out.push({...l, d: null, error: String(e)}); }
    }
  }
  await Promise.all([1,2,3,4].map(worker));
  return out;
}
"""


def to_vehicle(c: dict) -> Vehicle:
    d = c.get("d") or {}
    kind = c.get("kind")
    cond = "New" if kind == "new" else "CPO" if kind in ("cpo", "certified") or d.get("certified") else "Used"
    since = (d.get("since") or "")[:10] or None
    return Vehicle(
        condition=cond,
        status=NOT_SHOWN,
        year=to_int(d.get("year")),
        make=d.get("make") or "",
        model=d.get("model") or "",
        trim=d.get("trim") or "",
        vin=c["vin"],
        stock=d.get("stock"),
        msrp=money(d.get("msrp")) if cond == "New" else None,
        advertised_price=money(d.get("price")),
        mileage=to_int(d.get("miles")),
        exterior=d.get("ext"),
        interior=d.get("int"),
        engine=d.get("engine"),
        transmission=d.get("trans"),
        fuel=d.get("fuel"),
        in_inventory_since=since,
        listing_url=c.get("url"),
    )


def scrape(page, dealer: dict) -> list[Vehicle]:
    site = dealer["site"].rstrip("/")
    goto(page, site + "/inventory/new")
    rows = page.evaluate(JS)
    failed = [r for r in rows if r.get("d") is None]
    if rows and len(failed) > len(rows) * 0.2:
        raise RuntimeError(f"{len(failed)} of {len(rows)} vehicle lookups failed: {failed[0].get('error')}")
    out = [to_vehicle(r) for r in rows if r.get("d")]
    for v in out:
        v.listed_at = dealer.get("store") or ""
    return out
