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


def _scrape_with_retry(page, d: dict, log) -> list[Vehicle] | Exception:
    """One retry for a failed or empty read: sites sometimes fail once and work a minute later.
    Failures are returned (and cached by the caller) so a group site is tried at most twice."""
    for attempt in (1, 2):
        try:
            got = SCRAPERS[d["platform"]](page, d)
            if got or attempt == 2:
                return got
            log(f"[{d['name']}] no vehicles on the first try, retrying")
        except Exception as e:
            if attempt == 2:
                return e
            log(f"[{d['name']}] first try failed ({type(e).__name__}: {str(e)[:150]}), retrying")
        page.wait_for_timeout(5000)
    return []


def _read_dealer(page, d: dict, site_cache: dict, log) -> DealerResult:
    res = DealerResult(dealer=d)
    t0 = time.time()
    key = (d["platform"], d["site"].rstrip("/").lower())
    try:
        if key not in site_cache:
            log(f"[{d['name']}] scraping {d['site']} ({d['platform']})")
            site_cache[key] = _scrape_with_retry(page, d, log)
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
    return res


LATE_RETRY_WAIT_S = 180  # bot checks that hold a site at the start often clear a few minutes later


def run(dealers: list[dict], *, headless: bool = False, channel: str | None = None, log=print) -> list[DealerResult]:
    from playwright.sync_api import sync_playwright

    site_cache: dict[tuple[str, str], list[Vehicle] | Exception] = {}
    with sync_playwright() as pw:
        launch = {"headless": headless}
        if channel:
            launch["channel"] = channel
        browser = pw.chromium.launch(**launch)

        def new_page():
            ctx = browser.new_context(viewport={"width": 1400, "height": 900}, locale="en-US")
            return ctx.new_page()

        page = new_page()
        results = [_read_dealer(page, d, site_cache, log) for d in dealers]

        failed = [i for i, r in enumerate(results) if not r.ok]
        if failed:  # one last try at the end, in a fresh browser session
            log(f"{len(failed)} dealer(s) failed; trying them again in {LATE_RETRY_WAIT_S}s with a fresh session")
            time.sleep(LATE_RETRY_WAIT_S)
            page = new_page()
            for i in failed:
                d = results[i].dealer
                site_cache.pop((d["platform"], d["site"].rstrip("/").lower()), None)
            for i in failed:
                again = _read_dealer(page, results[i].dealer, site_cache, log)
                if again.ok:
                    again.error = ((again.error + "; ") if again.error else "") + "read on the end-of-run retry"
                    results[i] = again
        browser.close()
    return results
