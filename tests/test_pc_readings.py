from inventory import pc_readings
from inventory.model import Vehicle
from inventory.scrape import DealerResult


def _v(vin):
    return Vehicle(dealer="Bowman Chevrolet", condition="New", make="Chevrolet", model="Equinox", vin=vin,
                   at_this_store="Yes")


def test_failed_dealer_uses_recent_pc_reading(tmp_path):
    pc_readings.save(tmp_path, "2026-01-04", "Bowman Chevrolet", [_v("1"), _v("2")])
    ok = DealerResult(dealer={"name": "Matick Chevrolet"}, ok=True)
    bad = DealerResult(dealer={"name": "Bowman Chevrolet"}, ok=False, error="Blocked")
    assert pc_readings.fill_failed([ok, bad], tmp_path, "2026-01-04", log=lambda *_: None) == 1
    assert bad.ok and len(bad.vehicles) == 2 and "Windows PC on 2026-01-04" in bad.error
    assert bad.vehicles[0].report_column  # classified again on load


def test_old_or_future_readings_are_ignored(tmp_path):
    pc_readings.save(tmp_path, "2026-01-01", "Bowman Chevrolet", [_v("1")])
    assert pc_readings.latest(tmp_path, "2026-01-04", "Bowman Chevrolet") is None  # 3 days old
    pc_readings.save(tmp_path, "2026-01-05", "Bowman Chevrolet", [_v("1")])
    assert pc_readings.latest(tmp_path, "2026-01-04", "Bowman Chevrolet") is None  # after the run
    assert pc_readings.latest(tmp_path, "2026-01-06", "Bowman Chevrolet")[0] == "2026-01-05"
