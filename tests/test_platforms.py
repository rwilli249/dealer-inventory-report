"""Mapping tests using JSON shapes captured from each platform's live site in December 2026."""
from inventory.model import AT_FACTORY, IN_STOCK, IN_TRANSIT, NOT_SHOWN
from inventory.platforms import dealercom, dealerinspire, dealeron, teamvelocity


def test_dealeron_new_in_stock():
    v = dealeron.to_vehicle({
        "vin": "1G1YF3D33V5601655", "condition": "New", "cpo": False, "year": 2027, "make": "Chevrolet",
        "model": "Corvette Z06", "trim": "3LZ", "stock": "NC0146", "msrp": 151855, "internet": 0,
        "tagging": "151855", "miles": 2, "engine": "5.5L V8", "city": "Redford", "inStock": True,
        "inTransit": False, "inProd": False, "statusText": "In Stock", "since": "2026/11/27"})
    assert (v.condition, v.status, v.msrp, v.advertised_price, v.listed_at) == ("New", IN_STOCK, 151855, 151855, "Redford")


def test_dealeron_used_and_cpo():
    used = dealeron.to_vehicle({"vin": "x" * 17, "condition": "Used", "cpo": False, "msrp": 19995, "tagging": "19995"})
    cpo = dealeron.to_vehicle({"vin": "y" * 17, "condition": "Used", "cpo": True})
    assert used.condition == "Used" and used.msrp is None and used.advertised_price == 19995
    assert cpo.condition == "CPO"


def test_dealeron_transit_and_factory():
    assert dealeron.to_vehicle({"vin": "a" * 17, "condition": "New", "inTransit": True}).status == IN_TRANSIT
    assert dealeron.to_vehicle({"vin": "a" * 17, "condition": "New", "inProd": True}).status == AT_FACTORY


def test_dealercom_statuses_and_prices():
    base = {"vin": "JTEVA5BR3V5193276", "type": "new", "certified": False, "year": 2027, "make": "Toyota",
            "model": "4Runner", "trim": "SR5", "since": "Nov 27, 2026", "link": "/new/Toyota/x.htm",
            "pricing": {"internetPrice": "49788", "salePrice": "PLEASE_CALL", "msrp": "$49,788"},
            "attrs": {"engine": "2.4L", "exteriorColor": "Supersonic Red"}, "track": {"odometer": "0"}}
    v = dealercom.to_vehicle({**base, "status": "in_transit_at_factory"}, "https://www.toyotabyfox.com")
    assert v.status == AT_FACTORY and v.msrp == 49788 and v.advertised_price == 49788
    assert v.in_inventory_since == "11/27/2026"
    assert v.listing_url == "https://www.toyotabyfox.com/new/Toyota/x.htm"
    assert dealercom.to_vehicle({**base, "status": "live"}, "").status == IN_STOCK
    assert dealercom.to_vehicle({**base, "status": "in_transit"}, "").status == IN_TRANSIT
    used = dealercom.to_vehicle({**base, "type": "used", "status": "live", "certified": True}, "")
    assert used.condition == "CPO" and used.msrp is None


def test_teamvelocity_condition_from_url():
    v = teamvelocity.to_vehicle({"kind": "new", "vin": "2T36CRAV0VW50R704", "url": "u",
                                 "d": {"year": 2027, "make": "Toyota", "model": "RAV4", "msrp": 44829,
                                       "price": 45143, "since": "2026-12-14T00:00:00"}})
    assert (v.condition, v.status, v.in_inventory_since) == ("New", NOT_SHOWN, "2026-12-14")
    assert teamvelocity.to_vehicle({"kind": "cpo", "vin": "v" * 17, "d": {}}).condition == "CPO"


def test_dealerinspire_card():
    v = dealerinspire.to_vehicle({"text": "Compare\nIN STOCK\n2026 Tundra", "href": "h", "d": {
        "vin": "5TFMA5DB6TX410420", "stock": "1710420", "type": "New", "year": "2026", "make": "Toyota",
        "model": "Tundra", "trim": "1794 Edition", "price": 68856, "msrp": 74364,
        "date_in_stock": "2026-03-05T00:00:00.000Z", "location": "Victory Toyota of Canton"}})
    assert (v.condition, v.status, v.year, v.msrp, v.in_inventory_since) == ("New", IN_STOCK, 2026, 74364, "2026-03-05")
    assert v.listed_at == "Victory Toyota of Canton"
