"""Map each vehicle to the summary column it counts in ("Report Column") and, for full-size
pickups, its engine group (2.7 / 5.3 / 6.2).

Rules reproduce the ones used in the original workbook (see its footnotes):
  * Toyota: Tacoma/Tundra include i-FORCE MAX and Hybrid; 4Runner includes i-FORCE MAX.
    Corolla excludes Hybrid, Hatchback, Cross and GR Corolla. "RAV4 Hybrid" counts the
    RAV4 Plug-in Hybrid (and Prime); the 2026+ RAV4 is hybrid-only and counts as RAV4.
  * Chevrolet: Silverado All = Silverado 1500 only (no HD, no EV, no LD/LTD carry-overs).
    TrailBlazer includes Trailblazer Limited. Equinox/Blazer ICE exclude the EVs.
  * Buick GMC: Sierra (All) = Sierra 1500 only. Sierra HD = 2500HD + 3500HD.
    Encore GX includes Encore GX Limited. Yukon column = Yukon + Yukon XL.
  * Engine group: 2.7 = 2.7L / TurboMax, 5.3, 6.2. Anything else (3.0 diesel ...) = none.
"""
from __future__ import annotations

import re

_EXACT = {
    # Toyota
    "camry": "Camry",
    "camry hybrid": "Camry",
    "corolla": "Corolla",
    "grand highlander": "Grand Highlander",
    "grand highlander hybrid": "Grand Highlander Hybrid",
    "rav4": "RAV4",
    "rav4 hybrid": "RAV4 Hybrid",
    "rav4 plug-in hybrid": "RAV4 Hybrid",
    "rav4 prime": "RAV4 Hybrid",
    "sienna": "Sienna",
    # Chevrolet
    "trax": "Trax",
    "trailblazer": "TrailBlazer",
    "trailblazer limited": "TrailBlazer",
    "equinox": "Equinox ICE",
    "equinox ev": "Equinox EV",
    "blazer": "Blazer ICE",
    "blazer ev": "Blazer EV",
    "traverse": "Traverse",
    "silverado 1500": "Silverado All",
    # Buick GMC
    "enclave": "Enclave",
    "encore gx": "Encore GX",
    "encore gx limited": "Encore GX",
    "envision": "Envision",
    "envista": "Envista",
    "acadia": "Acadia",
    "sierra 1500": "Sierra (All)",
    "sierra 2500 hd": "Sierra HD",
    "sierra 2500hd": "Sierra HD",
    "sierra 3500 hd": "Sierra HD",
    "sierra 3500hd": "Sierra HD",
    "terrain": "Terrain",
    "yukon": "Yukon & Yukon XL",
    "yukon xl": "Yukon & Yukon XL",
}

_PREFIX = [  # (prefix, column) for model families that include variants
    ("4runner", "4Runner"),
    ("tacoma", "Tacoma"),
    ("tundra", "Tundra"),
]


def normalize_model(model: str | None) -> str:
    m = (model or "").strip().lower()
    m = re.sub(r"^(toyota|chevrolet|chevy|buick|gmc)\s+", "", m)
    m = re.sub(r"\s+", " ", m)
    return m


def report_column(make: str | None, model: str | None) -> str | None:
    m = normalize_model(model)
    if not m:
        return None
    if m in _EXACT:
        return _EXACT[m]
    for prefix, col in _PREFIX:
        if m == prefix or m.startswith(prefix + " "):
            return col
    return None


_ENGINE_RULES = [
    (re.compile(r"turbomax|\b2\.7\s*l?\b", re.I), "2.7"),
    (re.compile(r"\b5\.3\s*l?\b", re.I), "5.3"),
    (re.compile(r"\b6\.2\s*l?\b", re.I), "6.2"),
]


def engine_group(engine: str | None) -> str | None:
    if not engine:
        return None
    for rx, group in _ENGINE_RULES:
        if rx.search(engine):
            return group
    return None


def classify(v) -> None:
    """Fill v.report_column and v.engine_group in place."""
    v.report_column = report_column(v.make, v.model)
    v.engine_group = engine_group(v.engine)
