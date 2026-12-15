from inventory import ordering, snapshots
from inventory.classify import classify
from inventory.model import IN_STOCK, IN_TRANSIT, Vehicle
from inventory.scrape import DealerResult


def D(name, label):
    return {"name": name, "label": label, "brand": "toyota", "platform": "dealercom", "site": "x"}


def car(dealer, vin, model, status=IN_STOCK, since="2026-12-01"):
    v = Vehicle(dealer=dealer, vin=vin, condition="New", status=status, make="Toyota", model=model,
                in_inventory_since=since)
    classify(v)
    return v


def test_parse_date_formats():
    assert str(ordering.parse_date("2026/10/05")) == "2026-10-05"
    assert str(ordering.parse_date("11/06/2026")) == "2026-11-06"
    assert str(ordering.parse_date("2026-11-30T00:00:00")) == "2026-11-30"
    assert ordering.parse_date("junk") is None


def _week(tmp_path, fox_prev_rav4=10):
    """Week 1: Matick and a peer each hold 10 RAV4 and 10 Sienna. By week 2 the peer sold 8 RAV4,
    Matick sold 2 RAV4; nobody sold a Sienna."""
    m, p = D("Matick Toyota", "Matick Toyota"), D("Fox Toyota", "Fox")
    w1 = [DealerResult(m, [car("Matick Toyota", f"MR{i}", "RAV4") for i in range(10)]
                       + [car("Matick Toyota", f"MS{i}", "Sienna", since="2026-08-01") for i in range(10)], ok=True),
          DealerResult(p, [car("Fox Toyota", f"PR{i}", "RAV4") for i in range(10)]
                       + [car("Fox Toyota", f"PS{i}", "Sienna") for i in range(10)], ok=True)]
    snapshots.save(tmp_path, "2026-12-07", w1)
    w2 = [DealerResult(m, [car("Matick Toyota", f"MR{i}", "RAV4") for i in range(2, 10)]
                       + [car("Matick Toyota", f"MS{i}", "Sienna", since="2026-08-01") for i in range(10)], ok=True),
          DealerResult(p, [car("Fox Toyota", f"PR{i}", "RAV4") for i in range(8, 10)]
                       + [car("Fox Toyota", f"PN{i}", "RAV4", status=IN_TRANSIT) for i in range(6)]
                       + [car("Fox Toyota", f"PS{i}", "Sienna") for i in range(10)], ok=True)]
    prev_counts = {"Fox Toyota": ("2026-12-07", {"RAV4": fox_prev_rav4, "Sienna": 10})}
    return ordering.build_brand("toyota", w2, snapshots.previous(tmp_path, "2026-12-14"), prev_counts, "2026-12-14")


def test_left_stock_and_actions(tmp_path):
    o = _week(tmp_path)
    rows = {r["line"]: r for r in o.rows}
    assert rows["RAV4"]["left"] == 2 and rows["RAV4"]["on_hand"] == 8
    assert rows["Sienna"]["aged"] == 10 and rows["Sienna"]["action"] == "Hold / reduce"
    assert rows["RAV4"]["action"] == "Order more" and rows["RAV4"]["suggested"] > 0
    assert any("RAV4" in t for t in o.trends)


def test_significant_change_flagged(tmp_path):
    assert _week(tmp_path).changes == []  # Fox RAV4 10 -> 8 is under the +-5 unit threshold
    o = _week(tmp_path, fox_prev_rav4=20)  # 20 -> 8 on a fast-moving line
    (c,) = o.changes
    assert (c["dealer"], c["line"], c["change"], c["aligns"]) == ("Fox", "RAV4", -12, True)
    assert "fast-moving" in c["why"]


def test_first_week_needs_history(tmp_path):
    m = D("Matick Toyota", "Matick Toyota")
    o = ordering.build_brand("toyota", [DealerResult(m, [car("Matick Toyota", "A", "RAV4")], ok=True)], {}, {}, "2026-12-14")
    assert o.rows[0]["action"] == "Need 2nd week"


def test_matick_failed(tmp_path):
    o = ordering.build_brand("toyota", [DealerResult(D("Matick Toyota", "M"), ok=False)], {}, {}, "2026-12-14")
    assert not o.rows and "could not be read" in o.notes[0]


def test_short_gap_shows_inventory_only(tmp_path):
    m, p = D("Matick Toyota", "Matick Toyota"), D("Fox Toyota", "Fox")
    w1 = [DealerResult(m, [car("Matick Toyota", "A", "RAV4")], ok=True), DealerResult(p, [car("Fox Toyota", "B", "RAV4")], ok=True)]
    snapshots.save(tmp_path, "2026-12-10", w1)
    o = ordering.build_brand("toyota", w1, snapshots.previous(tmp_path, "2026-12-14"), {}, "2026-12-14")
    assert o.rows[0]["action"] == "Need 2nd week" and "only 4 days old" in o.notes[0]
