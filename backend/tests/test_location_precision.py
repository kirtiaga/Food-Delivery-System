from datetime import timedelta
from decimal import Decimal

import pytest

from backend.app import geocoding, geocoding_store, google_maps, rider
from backend.app.extensions import db
from backend.app.models import CustomerAddress, DeliveryTrip, GeocodingCache, GeocodingRateLimit
from backend.app.time_utils import utc_now
from backend.tests.test_address_geocoding import PAYLOAD, result
from backend.tests.test_address_geocoding import service as service
from backend.tests.test_delivery_workflow_improvements import trip_id_for
from backend.tests.test_delivery_workflow_improvements import world as world
from backend.tests.test_ordering import _add_to_cart, _create_user, _login, _post, _put


@pytest.fixture
def fast_geocoding(app, service, monkeypatch):
    """Advance a shared fake clock whenever the address service waits."""
    clock = {"now": utc_now(), "monotonic": 1000.0}

    def sleep(seconds):
        clock["now"] += timedelta(seconds=seconds)
        clock["monotonic"] += seconds

    monkeypatch.setattr(geocoding.time, "sleep", sleep)
    monkeypatch.setattr(geocoding.time, "monotonic", lambda: clock["monotonic"])
    monkeypatch.setattr(geocoding_store, "utc_now", lambda: clock["now"])
    monkeypatch.setattr(geocoding_store, "_now", lambda session: clock["now"])
    monkeypatch.setattr(geocoding, "_last_request", 0.0)
    return service


def create(world, **values):
    response = _post(world["customer"], "/api/customer/addresses", json={**PAYLOAD, **values})
    assert response.status_code == 201, response.json
    return response.json["address"]


def test_precision_is_saved_cached_and_preserved_when_editing(world, fast_geocoding):
    app = world["app"]
    service = fast_geocoding
    service["results"] = lambda query: [] if query.startswith("Flat 12") else [result()]

    exact = create(world, label="Exact")
    approximate = create(world, label="Approximate", addressText="Flat 12, MI Road")
    assert exact["locationPrecision"] == "EXACT"
    assert approximate["locationPrecision"] == "APPROXIMATE"

    requests = len(service["requests"])
    geocoding._cache.clear()
    cached = create(world, label="Cached", addressText="Flat 12, MI Road")
    assert cached["locationPrecision"] == "APPROXIMATE"
    assert len(service["requests"]) == requests

    renamed = _put(
        world["customer"],
        f"/api/customer/addresses/{approximate['id']}",
        json={**PAYLOAD, "label": "Renamed", "addressText": "Flat 12, MI Road"},
    )
    assert renamed.status_code == 200, renamed.json
    assert renamed.json["address"]["locationPrecision"] == "APPROXIMATE"

    with app.app_context():
        entries = db.session.execute(db.select(GeocodingCache)).scalars().all()
        assert len(entries) == 2
        assert all(len(entry.key) == 64 and "road" not in entry.key for entry in entries)


def test_negative_cache_expiry_and_refresh(world, fast_geocoding):
    app = world["app"]
    service = fast_geocoding
    service["results"] = []
    address = create(world)
    assert address["locationPrecision"] == "NONE"

    geocoding._cache.clear()
    count = len(service["requests"])
    assert create(world, label="Second")["locationPrecision"] == "NONE"
    assert len(service["requests"]) == count

    geocoding._cache.clear()
    with app.app_context():
        for entry in db.session.execute(db.select(GeocodingCache)).scalars():
            entry.expires_at = utc_now() - timedelta(seconds=1)
        db.session.commit()
        assert geocoding_store.purge_geocoding_cache() == 1

    service["results"] = [result()]
    path = f"/api/customer/addresses/{address['id']}"
    refreshed = _put(world["customer"], path, json={**PAYLOAD, "refreshLocation": True})
    assert refreshed.status_code == 200, refreshed.json
    assert refreshed.json["address"]["locationPrecision"] == "EXACT"

    _create_user(app, email="other@example.test")
    other = app.test_client()
    _login(other, email="other@example.test")
    denied = _put(other, path, json={**PAYLOAD, "refreshLocation": True})
    assert denied.status_code == 404


@pytest.mark.parametrize(
    "extra",
    [
        {"latitude": 26.91, "longitude": 75.78, "locationPrecision": "NONE"},
        {"latitude": 26.91, "longitude": 75.78, "locationPrecision": ["EXACT"]},
        {"latitude": 26.91, "longitude": 75.78, "locationPrecision": None},
    ],
)
def test_invalid_location_precision_is_rejected(world, extra):
    response = _post(world["customer"], "/api/customer/addresses", json={**PAYLOAD, **extra})
    assert response.status_code == 400


@pytest.mark.parametrize(
    "extra",
    [
        {"refreshLocation": "yes"},
        {"refreshLocation": True, "latitude": 26.91, "longitude": 75.78},
    ],
)
def test_invalid_refresh_request_is_rejected(world, extra):
    response = _put(
        world["customer"],
        f"/api/customer/addresses/{world['address_id']}",
        json={**PAYLOAD, **extra},
    )
    assert response.status_code == 400


@pytest.mark.parametrize("first", ["APPROXIMATE", "EXACT"])
def test_approximate_locations_are_excluded_from_saver_batches(world, first):
    app = world["app"]
    customer = world["customer"]
    coordinates = {"latitude": 26.9124, "longitude": 75.7873}
    approximate = create(world, label="Approximate", locationPrecision="APPROXIMATE", **coordinates)
    exact = create(world, label="Exact", locationPrecision="EXACT", **coordinates)
    initial = approximate if first == "APPROXIMATE" else exact
    following = exact if first == "APPROXIMATE" else approximate

    first_order = world["place"]("SAVER", initial["id"])
    assert _add_to_cart(customer, world["restaurant_id"], world["item_id"]).status_code == 200
    preview = _post(customer, "/api/batches/check", json={"addressId": following["id"]})
    assert preview.status_code == 200, preview.json
    assert preview.json["saver"]["willJoinBatch"] is False

    # Place through the existing cart because world["place"] adds another cart item.
    placed = _post(
        customer,
        "/api/orders",
        json={"addressId": following["id"], "deliveryType": "SAVER"},
    )
    assert placed.status_code == 201, placed.json
    second_order = placed.json["order"]["id"]
    assert trip_id_for(app, first_order) != trip_id_for(app, second_order)

    approximate_order = first_order if first == "APPROXIMATE" else second_order
    details = customer.get(f"/api/orders/{approximate_order}").json["order"]
    assert details["locationPrecision"] == "APPROXIMATE"

    restaurant = world["restaurant"].get("/api/restaurant/orders")
    assert restaurant.status_code == 200, restaurant.json
    matching = [order for order in restaurant.json["orders"] if order["id"] == approximate_order]
    assert len(matching) == 1
    assert matching[0]["locationPrecision"] == "APPROXIMATE"

    with app.app_context():
        trip = db.session.get(DeliveryTrip, trip_id_for(app, approximate_order))
        assert rider._trip_payloads([trip])[0]["orders"][0]["locationPrecision"] == "APPROXIMATE"

    # Changing the saved address does not change the order's delivery snapshot.
    updated = _put(
        customer,
        f"/api/customer/addresses/{approximate['id']}",
        json={**PAYLOAD, "label": "Approximate", **coordinates, "locationPrecision": "EXACT"},
    )
    assert updated.status_code == 200, updated.json
    assert updated.json["address"]["locationPrecision"] == "EXACT"
    assert (
        customer.get(f"/api/orders/{approximate_order}").json["order"]["locationPrecision"]
        == "APPROXIMATE"
    )


def test_legacy_address_keeps_existing_batching_behavior(world):
    app = world["app"]
    with app.app_context():
        assert db.session.get(CustomerAddress, world["address_id"]).location_precision is None
    first = world["place"]("SAVER")
    second = world["place"]("SAVER")
    assert trip_id_for(app, first) == trip_id_for(app, second)


def test_shared_rate_limit_waits_and_times_out(app, monkeypatch):
    clock = {"now": utc_now(), "elapsed": 0.0}
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        clock["elapsed"] += seconds
        clock["now"] += timedelta(seconds=seconds)

    monkeypatch.setattr(geocoding_store, "_now", lambda session: clock["now"])
    monkeypatch.setattr(geocoding_store.time, "sleep", sleep)
    monkeypatch.setattr(geocoding_store.time, "monotonic", lambda: clock["elapsed"])

    with app.app_context():
        geocoding_store.wait_for_request("https://geocoder.example.test/search")
        assert waits == []
        geocoding_store.wait_for_request("https://geocoder.example.test/search")
        # SQL Server stores timestamps with millisecond precision.
        assert 1.0 <= sum(waits) <= 1.02

        row = db.session.execute(db.select(GeocodingRateLimit)).scalar_one()
        row.next_request_at = clock["now"] + timedelta(seconds=60)
        db.session.commit()
        with pytest.raises(TimeoutError):
            geocoding_store.wait_for_request("https://geocoder.example.test/search")


@pytest.mark.parametrize(
    ("location_type", "types", "partial", "expected"),
    [
        ("ROOFTOP", ["street_address"], False, "EXACT"),
        ("GEOMETRIC_CENTER", ["premise"], False, "EXACT"),
        ("GEOMETRIC_CENTER", ["route"], False, "APPROXIMATE"),
        ("APPROXIMATE", ["street_address"], False, "APPROXIMATE"),
        ("ROOFTOP", ["street_address"], True, "APPROXIMATE"),
    ],
)
def test_google_reports_location_precision(monkeypatch, location_type, types, partial, expected):
    google_result = {
        "types": types,
        "partial_match": partial,
        "geometry": {"location": {"lat": 26.91, "lng": 75.78}, "location_type": location_type},
        "address_components": [
            {"long_name": "Jaipur", "short_name": "Jaipur", "types": ["locality"]},
            {
                "long_name": "Rajasthan",
                "short_name": "RJ",
                "types": ["administrative_area_level_1"],
            },
            {"long_name": "India", "short_name": "IN", "types": ["country"]},
        ],
    }
    monkeypatch.setattr(google_maps, "_geocode", lambda query: [google_result])
    point = google_maps.google_geocode("MI Road", "Jaipur", "Rajasthan")
    assert point == (Decimal("26.91"), Decimal("75.78"))
    assert geocoding_store.precision_of(point) == expected
    assert google_maps._location(point)["locationPrecision"] == expected
