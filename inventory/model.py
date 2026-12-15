"""Vehicle record and the column layout used in every dealer tab and in 'All Vehicles'."""
from __future__ import annotations

from dataclasses import dataclass, fields

IN_STOCK = "In stock"
IN_TRANSIT = "In transit"
AT_FACTORY = "In production / at factory"
NOT_SHOWN = "Not shown"


@dataclass
class Vehicle:
    dealer: str = ""
    listed_at: str = ""
    at_this_store: str = "Yes"
    condition: str = ""  # New / Used / CPO
    status: str = NOT_SHOWN
    year: int | None = None
    make: str = ""
    model: str = ""
    trim: str = ""
    report_column: str | None = None
    engine_group: str | None = None
    vin: str = ""
    stock: str | None = None
    msrp: float | None = None
    advertised_price: float | None = None
    mileage: int | None = None
    exterior: str | None = None
    interior: str | None = None
    engine: str | None = None
    transmission: str | None = None
    fuel: str | None = None
    in_inventory_since: str | None = None
    listing_url: str | None = None


COLUMNS = [
    "Dealer", "Listed At", "At This Store", "Condition", "Status", "Year", "Make", "Model", "Trim",
    "Report Column", "Engine Group", "VIN", "Stock #", "MSRP", "Advertised Price", "Mileage",
    "Exterior", "Interior", "Engine", "Transmission", "Fuel", "In Inventory Since", "Listing URL",
]
FIELDS = [f.name for f in fields(Vehicle)]
assert len(COLUMNS) == len(FIELDS)


def to_row(v: Vehicle) -> list:
    return [getattr(v, f) for f in FIELDS]


def from_row(row) -> Vehicle:
    return Vehicle(**dict(zip(FIELDS, row)))


def money(x) -> float | None:
    """'$49,788' / '49788' / 49788 -> 49788.0. Anything unparseable (e.g. 'PLEASE_CALL') -> None."""
    if x is None or x == "":
        return None
    if isinstance(x, (int, float)):
        return float(x) if x > 0 else None
    s = str(x).replace("$", "").replace(",", "").strip()
    try:
        v = float(s)
    except ValueError:
        return None
    return v if v > 0 else None


def to_int(x) -> int | None:
    if x is None or x == "":
        return None
    if isinstance(x, (int, float)):
        return int(x)
    digits = "".join(ch for ch in str(x) if ch.isdigit())
    return int(digits) if digits else None
