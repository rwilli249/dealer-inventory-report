"""Run every dealer's scraper in one browser and return vehicles plus a run log."""
from __future__ import annotations

import time
import traceback
from dataclasses import dataclass, field

from .browser import BlockedError, same_store
from .classify import classify
from .model import Vehicle
from .platforms import SCRAPERS


@dataclass
class DealerResult:
    dealer: dict
    vehicles: list[Vehicle] = field(default_factory=list)
    ok: bool = False
    error: str | None = None
    seconds: float = 0.0


def _assign_store(dealer: dict, raw: list[Vehicle]) -> tuple[list[Vehicle], str | None]:
    """Copy raw site rows to this dealer, marking or dropping other stores' units."""
    store = dealer.get("store")
    rows = [Vehicle(**{**v.__dict__}) for v in raw]
    for v in rows:
        v.dealer = dealer["name"]
        v.at_this_store = "Yes" if same_store(store, v.listed_at) or not v.listed_at else "No"
        classify(v)
    note = None
    mine = [v for v in rows if v.at_this_store == "Yes"]
    if store and rows and not mine:
        note = f"No units matched store '{store}'; check the store setting. All rows kept and marked No."
        return rows, note
    if dealer.get("drop_other_stores"):
        rows = mine
    return rows, note


def run(dealers: list[dict], *, headless: bool = False, channel: str | None = None, log=print) -> list[DealerResult]:
    from playwright.sync_api import sync_playwright

    results: list[DealerResult] = []
    site_cache: dict[tuple[str, str], list[Vehicle] | Exception] = {}
    with sync_playwright() as pw:
        launch = {"headless": headless}
        if channel:
            launch["channel"] = channel
        browser = pw.chromium.launch(**launch)
        context = browser.new_context(viewport={"width": 1400, "height": 900}, locale="en-US")
        page = context.new_page()
        for d in dealers:
            res = DealerResult(dealer=d)
            t0 = time.time()
            key = (d["platform"], d["site"].rstrip("/").lower())
            try:
                if key not in site_cache:
                    log(f"[{d['name']}] scraping {d['site']} ({d['platform']})")
                    try:
                        site_cache[key] = SCRAPERS[d["platform"]](page, d)
                    except Exception as e:  # cache failures too, so a group site is tried once
                        site_cache[key] = e
                cached = site_cache[key]
                if isinstance(cached, Exception):
                    raise cached
                if not cached:
                    raise RuntimeError("the site returned no vehicles")
                res.vehicles, note = _assign_store(d, cached)
                res.ok = True
                res.error = note
                log(f"[{d['name']}] {len(res.vehicles)} vehicles")
            except BlockedError as e:
                res.error = f"Blocked: {e}"
                log(f"[{d['name']}] BLOCKED: {e}")
            except Exception as e:
                res.error = f"{type(e).__name__}: {e}"
                log(f"[{d['name']}] FAILED: {res.error}")
                log(traceback.format_exc(limit=3))
            res.seconds = round(time.time() - t0, 1)
            results.append(res)
        browser.close()
    return results
