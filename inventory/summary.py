"""Summary-sheet definitions and count logic (pure Python, no Excel)."""
from __future__ import annotations

from .model import IN_STOCK, NOT_SHOWN, Vehicle

# Each column: (header, predicate over a vehicle already known to be at this store).
# Model columns count New units only; "Used" counts Used + CPO.


def _new_col(col: str):
    return lambda v: v.condition == "New" and v.report_column == col


def _new_engine(col: str, eng: str):
    return lambda v: v.condition == "New" and v.report_column == col and v.engine_group == eng


def _new_makes(*makes: str):
    ms = {m.lower() for m in makes}
    return lambda v: v.condition == "New" and (v.make or "").lower() in ms


def _new_makes_in_stock(*makes: str):
    f = _new_makes(*makes)
    return lambda v: f(v) and v.status == IN_STOCK


_USED = ("Used", lambda v: v.condition != "New")

SHEETS = {
    "toyota": {
        "title": "Toyota Summary",
        "heading": "Toyota New-Vehicle Inventory by Dealer",
        "columns": [(c, _new_col(c)) for c in (
            "4Runner", "Camry", "Corolla", "Grand Highlander", "Grand Highlander Hybrid",
            "RAV4", "RAV4 Hybrid", "Sienna", "Tacoma", "Tundra")]
        + [("Total New Available", _new_makes("Toyota")), _USED,
           ("New In Stock Now", _new_makes_in_stock("Toyota"))],
        "notes": [
            "* Tacoma and Tundra include i-FORCE MAX/Hybrid. 4Runner includes 4Runner i-FORCE MAX. Camry includes Camry Hybrid. Corolla excludes Hybrid, Hatchback, Cross and GR Corolla.",
            '* "RAV4 Hybrid" counts the RAV4 Plug-in Hybrid. The 2026+ RAV4 is hybrid-only, so dealers no longer list a separate "RAV4 Hybrid" model.',
            "* Page Toyota's site does not show in-stock vs in-transit, so its New In Stock Now is blank.",
        ],
    },
    "chevrolet": {
        "title": "Chevrolet Summary",
        "heading": "Chevrolet New-Vehicle Inventory by Dealer",
        "columns": [(c, _new_col(c)) for c in (
            "Trax", "TrailBlazer", "Equinox ICE", "Equinox EV", "Blazer ICE", "Blazer EV", "Traverse",
            "Silverado All")]
        + [("Silverado 2.7", _new_engine("Silverado All", "2.7")),
           ("Silverado 5.3", _new_engine("Silverado All", "5.3")),
           ("Silverado 6.2", _new_engine("Silverado All", "6.2")),
           _USED, ("All New", _new_makes("Chevrolet")), ("New In Stock Now", _new_makes_in_stock("Chevrolet"))],
        "notes": [
            '* Silverado All = Silverado 1500 only (no HD, no EV). 2.7 = TurboMax. Trucks with the 3.0 diesel or other engines are in "All" but not in 2.7/5.3/6.2.',
            "* TrailBlazer includes Trailblazer Limited. Equinox ICE / Blazer ICE exclude the EV versions.",
            "* Bowman's site does not list engines or lot status on its result cards, so Bowman's Silverado engine columns and New In Stock Now are blank.",
            "* Feldman Novi/Livonia and LaFontaine Plymouth come from group websites; only that store's units are counted.",
        ],
    },
    "buick_gmc": {
        "title": "Buick GMC Summary",
        "heading": "Buick GMC New-Vehicle Inventory by Dealer",
        "columns": [(c, _new_col(c)) for c in ("Enclave", "Encore GX", "Envision", "Envista", "Acadia", "Sierra (All)")]
        + [("Sierra 2.7", _new_engine("Sierra (All)", "2.7")),
           ("Sierra 5.3", _new_engine("Sierra (All)", "5.3")),
           ("Sierra 6.2", _new_engine("Sierra (All)", "6.2")),
           ("Sierra HD", _new_col("Sierra HD")), ("Terrain", _new_col("Terrain")),
           ("Yukon & Yukon XL", _new_col("Yukon & Yukon XL")),
           ("Total New Available", _new_makes("Buick", "GMC")), _USED,
           ("New In Stock Now", _new_makes_in_stock("Buick", "GMC"))],
        "notes": [
            "* Sierra (All) = Sierra 1500 only. Sierra HD = 2500HD + 3500HD and is not in Sierra (All). 2.7 = TurboMax. Encore GX includes Encore GX Limited.",
            "* Moran = Moran Buick GMC in Taylor. Serra = Serra Buick GMC in Washington Twp. Lafontaine = LaFontaine Buick GMC in Highland.",
        ],
    },
}

COMMON_NOTES = [
    "Top number in each block: count this run. Bottom number: change vs the previous run shown below (green up, red down, yellow flat).",
    '* New counts include in-transit and at-factory units, as dealer sites list them. "New In Stock Now" counts only units the site shows on the lot.',
    "* Used includes CPO and only counts units at that store.",
    '* A dealer marked FAILED could not be read this run; see the "Run Log" sheet. Its numbers are left blank, not zero.',
]

# Columns whose value is meaningless for a platform (shown blank instead of a misleading 0).
BLANK_FOR_PLATFORM = {
    "teamvelocity": {"New In Stock Now"},
    "dealerinspire": {"Silverado 2.7", "Silverado 5.3", "Silverado 6.2", "Sierra 2.7", "Sierra 5.3", "Sierra 6.2"},
}


def counts_for(brand: str, vehicles: list[Vehicle], platform: str | None = None) -> dict[str, int | None]:
    sheet = SHEETS[brand]
    mine = [v for v in vehicles if v.at_this_store == "Yes"]
    blanks = set(BLANK_FOR_PLATFORM.get(platform or "", set()))
    new = [v for v in mine if v.condition == "New"]
    if new and all(v.status == NOT_SHOWN for v in new):  # site doesn't say what's on the lot
        blanks.add("New In Stock Now")
    return {h: (None if h in blanks else sum(1 for v in mine if f(v))) for h, f in sheet["columns"]}
