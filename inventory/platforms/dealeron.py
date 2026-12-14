"""DealerOn sites (VDP URLs look like /new-City-2026-Chevrolet-Blazer-2LT-VIN).

The search page loads its cards from
  /api/vhcliaa/vehicle-pages/cosmos/srp/vehicles/{dealerId}/{pageId}?host=..&baseFilter=..&pt=N&pn=96
We open the search page in the browser, read dealerId/pageId/BaseFilter from it, and page
through that same JSON from inside the page.
"""
from __future__ import annotations

from ..browser import goto
from ..model import AT_FACTORY, IN_STOCK, IN_TRANSIT, NOT_SHOWN, Vehicle, money, to_int

JS = r"""
async () => {
  for (let i = 0; i < 20 && !performance.getEntriesByType('resource').some(e => e.name.includes('/cosmos/srp/vehicles/')); i++)
    await new Promise(r => setTimeout(r, 500));
  const html = document.documentElement.outerHTML;
  let dealerId = null, pageId = null, baseFilter = null;
  const tag = document.getElementById('dealeron_tagging_data');
  if (tag) { try { const t = JSON.parse(tag.textContent); dealerId = t.dealerId; pageId = t.pageId; } catch (e) {} }
  if (!pageId) { const m = html.match(/"PageId"\s*:\s*(\d+)/); if (m) pageId = m[1]; }
  if (!dealerId) { const m = html.match(/"DealerId"\s*:\s*(\d+)/); if (m) dealerId = m[1]; }
  // Prefer the exact filter the page itself used for its first request.
  for (const e of performance.getEntriesByType('resource')) {
    if (!e.name.includes('/cosmos/srp/vehicles/')) continue;
    const raw = new URL(e.name).searchParams.get('baseFilter');
    if (raw) { try { baseFilter = atob(raw); } catch (err) {} }
  }
  const bf = baseFilter ? null : html.match(/"BaseFilter"\s*:\s*"((?:[^"\\]|\\.)*)"/);
  if (bf) { try { baseFilter = JSON.parse('"' + bf[1] + '"'); } catch (e) { baseFilter = bf[1]; } }
  if (!dealerId || !pageId) throw new Error('DealerOn ids not found on ' + location.href);
  if (!baseFilter) baseFilter = location.pathname.toLowerCase().includes('used') ? "type='u'" : "type='n'";
  const cards = [];
  let pt = 1, totalPages = 1;
  while (pt <= totalPages && pt <= 200) {
    const url = `/api/vhcliaa/vehicle-pages/cosmos/srp/vehicles/${dealerId}/${pageId}?host=${location.host}` +
                `&baseFilter=${encodeURIComponent(btoa(baseFilter))}&pt=${pt}&pn=96`;
    const r = await fetch(url, {credentials: 'include'});
    if (!r.ok) throw new Error('DealerOn API ' + r.status + ' on page ' + pt);
    const j = await r.json();
    totalPages = (j.Paging && j.Paging.PaginationDataModel && j.Paging.PaginationDataModel.TotalPages) || 1;
    for (const c of (j.DisplayCards || [])) {
      const v = c.VehicleCard; if (!v || !v.VehicleVin) continue;
      cards.push({
        vin: v.VehicleVin, condition: v.VehicleCondition, cpo: v.VehicleCpo, year: v.VehicleYear,
        make: v.VehicleMake, model: v.VehicleModel, trim: v.VehicleTrim, stock: v.VehicleStockNumber,
        msrp: v.VehicleMsrp, internet: v.VehicleInternetPrice, tagging: v.TaggingPrice, miles: v.VehicleMileage,
        ext: v.ExteriorColorLabel, int: v.InteriorColorLabel, engine: v.VehicleEngine,
        trans: v.VehicleTransmission, fuel: v.VehicleFuelType, since: v.VehicleTaggingInventoryDate,
        url: v.VehicleDetailUrl, city: v.DealerLocatedAtCity, locId: v.DealerLocatedAtId,
        inStock: v.VehicleInStock, inTransit: v.VehicleInTransit, inProd: v.VehicleInProduction,
        statusText: v.VehicleStatusModel && v.VehicleStatusModel.StatusText,
      });
    }
    pt++;
  }
  return cards;
}
"""


def _status(c: dict) -> str:
    if c.get("inProd"):
        return AT_FACTORY
    if c.get("inTransit"):
        return IN_TRANSIT
    if c.get("inStock"):
        return IN_STOCK
    text = (c.get("statusText") or "").lower()
    if "transit" in text:
        return IN_TRANSIT
    if "production" in text or "factory" in text or "build" in text:
        return AT_FACTORY
    if "stock" in text:
        return IN_STOCK
    return NOT_SHOWN


def to_vehicle(c: dict) -> Vehicle:
    cond = c.get("condition") or ""
    if c.get("cpo"):
        cond = "CPO"
    elif cond.lower() != "new":
        cond = "Used"
    else:
        cond = "New"
    return Vehicle(
        listed_at=(c.get("city") or "").replace("+", " "),
        condition=cond,
        status=_status(c),
        year=to_int(c.get("year")),
        make=c.get("make") or "",
        model=c.get("model") or "",
        trim=c.get("trim") or "",
        vin=(c.get("vin") or "").upper(),
        stock=c.get("stock"),
        msrp=money(c.get("msrp")) if cond == "New" else None,
        advertised_price=money(c.get("internet")) or money(c.get("tagging")),
        mileage=to_int(c.get("miles")),
        exterior=c.get("ext"),
        interior=c.get("int"),
        engine=c.get("engine"),
        transmission=c.get("trans"),
        fuel=c.get("fuel"),
        in_inventory_since=c.get("since"),
        listing_url=c.get("url"),
    )


def scrape(page, dealer: dict) -> list[Vehicle]:
    site = dealer["site"].rstrip("/")
    out: dict[str, Vehicle] = {}
    for path in ("/searchnew.aspx", "/searchused.aspx"):
        goto(page, site + path)
        for c in page.evaluate(JS):
            v = to_vehicle(c)
            out.setdefault(v.vin, v)
    return list(out.values())
