import pytest

from inventory.classify import engine_group, report_column


@pytest.mark.parametrize("make,model,col", [
    ("Toyota", "4Runner i-FORCE MAX", "4Runner"),
    ("Toyota", "Camry Hybrid", "Camry"),
    ("Toyota", "Corolla", "Corolla"),
    ("Toyota", "Corolla Hybrid", None),
    ("Toyota", "Corolla Cross", None),
    ("Toyota", "GR Corolla", None),
    ("Toyota", "RAV4 Plug-in Hybrid", "RAV4 Hybrid"),
    ("Toyota", "RAV4 Plug-In Hybrid", "RAV4 Hybrid"),
    ("Toyota", "Tacoma i-FORCE MAX", "Tacoma"),
    ("Toyota", "Tundra i-FORCE MAX", "Tundra"),
    ("Chevrolet", "Trailblazer Limited", "TrailBlazer"),
    ("Chevrolet", "Equinox EV", "Equinox EV"),
    ("Chevrolet", "Silverado 1500", "Silverado All"),
    ("Chevrolet", "Silverado 1500 LTD", None),
    ("Chevrolet", "Silverado 2500 HD", None),
    ("Chevrolet", "Traverse Limited", None),
    ("GMC", "Sierra 2500 HD", "Sierra HD"),
    ("GMC", "Sierra 1500", "Sierra (All)"),
    ("GMC", "Yukon XL", "Yukon & Yukon XL"),
    ("Buick", "Encore GX Limited", "Encore GX"),
    ("Buick", "Encore", None),
])
def test_report_column(make, model, col):
    assert report_column(make, model) == col


@pytest.mark.parametrize("engine,group", [
    ("TurboMax engine", "2.7"),
    ("Engine: 2.7L, Turbo", "2.7"),
    ("5.3L EcoTec3 V8 engine", "5.3"),
    ("Engine: 6.2L, EcoTec3 V-8, DI, Dynamic F", "6.2"),
    ("3.0L Duramax Turbo Diesel engine", None),
    ("5.7L V8 gas engine", None),
    (None, None),
])
def test_engine_group(engine, group):
    assert engine_group(engine) == group
