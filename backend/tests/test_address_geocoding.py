import json
from decimal import Decimal
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy import true

from backend.app import geocoding, rider
from backend.app.extensions import db
from backend.app.models import (
    CustomerAddress,
    CustomerOrder,
    DeliveryTrip,
    MenuItem,
    Restaurant,
    TripOrder,
)
from backend.tests.test_ordering import (
    _add_to_cart,
    _create_address,
    _create_restaurant,
    _create_user,
    _login,
    _place_order,
    _post,
    _put,
)


def result(latitude="26.923932", longitude="75.826865", **overrides):
    data = {
        "lat": latitude,
        "lon": longitude,
        "addresstype": "road",
        "type": "residential",
        "place_rank": 26,
        "display_name": "MI Road, Jaipur, Rajasthan, India",
        "address": {"road": "MI Road", "city": "Jaipur", "state": "Rajasthan"},
    }
    data.update(overrides)
    return data


@pytest.fixture
def service(app, monkeypatch):
    app.config["GEOCODING_URL"] = geocoding.DEFAULT_GEOCODING_URL
    geocoding._cache.clear()
    monkeypatch.setattr(geocoding.time, "sleep", lambda _: None)
    state = {"results": [result()], "requests": [], "error": None}

    class Response:
        def __init__(self, data):
            self.data = data

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, limit):
            return json.dumps(self.data).encode()

    def urlopen(request, timeout):
        query = parse_qs(urlsplit(request.full_url).query)["q"][0]
        state["requests"].append((query, request.get_header("User-agent")))
        if state["error"]:
            raise state["error"]
        results = state["results"]
        if callable(results):
            results = results(query)
        return Response(results)

    monkeypatch.setattr(geocoding, "urlopen", urlopen)
    yield state
    geocoding._cache.clear()


@pytest.fixture
def customer(app, client):
    _create_restaurant(app)
    customer_id = _create_user(app)
    _login(client)
    return customer_id


PAYLOAD = {
    "label": "Friend",
    "addressText": "MI Road",
    "city": "Jaipur",
    "stateProvince": "Rajasthan",
}


def saved(app):
    with app.app_context():
        return [
            (address.address_text, address.latitude, address.longitude)
            for address in db.session.execute(
                db.select(CustomerAddress).order_by(CustomerAddress.id)
            ).scalars()
        ]


def test_typed_address_is_geocoded_and_cached(app, client, customer, service):
    response = _post(client, "/api/customer/addresses", json=PAYLOAD)
    assert response.status_code == 201, response.json
    assert "latitude" not in response.json["address"]
    assert saved(app) == [("MI Road", Decimal("26.923932"), Decimal("75.826865"))]
    assert service["requests"][0][0] == "MI Road, Jaipur, Rajasthan"
    assert service["requests"][0][1].startswith("FoodDeliverySystem/")

    second = _post(client, "/api/customer/addresses", json={**PAYLOAD, "label": "Another friend"})
    assert second.status_code == 201
    assert len(service["requests"]) == 1


def test_lookup_falls_back_from_house_details_to_street(app, client, customer, service):
    service["results"] = lambda query: [] if query.startswith("Flat 12") else [result()]
    response = _post(
        client,
        "/api/customer/addresses",
        json={**PAYLOAD, "addressText": "Flat 12, MI Road"},
    )
    assert response.status_code == 201, response.json
    assert [query for query, _ in service["requests"]] == [
        "Flat 12, MI Road, Jaipur, Rajasthan",
        "MI Road, Jaipur, Rajasthan",
    ]
    assert saved(app)[0][0] == "Flat 12, MI Road"


@pytest.mark.parametrize(
    "results",
    [
        [],
        [result(addresstype="city", type="city", place_rank=16)],
        [
            result(
                display_name="MI Road, Delhi, India",
                address={"city": "Delhi", "state": "Delhi"},
            )
        ],
        [result(latitude="invalid")],
        [result(latitude="91")],
    ],
)
def test_unusable_lookup_saves_written_address_without_coordinates(
    app, client, customer, service, results
):
    service["results"] = results
    response = _post(client, "/api/customer/addresses", json=PAYLOAD)
    assert response.status_code == 201, response.json
    assert saved(app) == [("MI Road", None, None)]


def test_service_failure_and_invalid_requests(app, client, customer, service):
    invalid = _post(client, "/api/customer/addresses", json={**PAYLOAD, "addressText": ""})
    assert invalid.status_code == 400
    partial = _post(client, "/api/customer/addresses", json={**PAYLOAD, "latitude": 26})
    assert partial.status_code == 400
    anonymous = app.test_client().post("/api/customer/addresses", json=PAYLOAD)
    assert anonymous.status_code == 401
    assert service["requests"] == []

    service["error"] = URLError("offline")
    response = _post(client, "/api/customer/addresses", json=PAYLOAD)
    assert response.status_code == 201
    assert saved(app) == [("MI Road", None, None)]

    manual = _post(
        client,
        "/api/customer/addresses",
        json={**PAYLOAD, "label": "Manual", "latitude": 26.9, "longitude": 75.8},
    )
    assert manual.status_code == 201
    assert len(service["requests"]) == 1


def test_editing_address_geocodes_only_changed_address(app, client, customer, service):
    address_id = _create_address(app, customer)
    original = saved(app)[0]
    path = f"/api/customer/addresses/{address_id}"

    renamed = _put(client, path, json={**PAYLOAD, "addressText": original[0]})
    assert renamed.status_code == 200, renamed.json
    assert saved(app)[0] == original
    assert service["requests"] == []

    service["error"] = URLError("offline")
    offline = _put(client, path, json={**PAYLOAD, "addressText": "My own building"})
    assert offline.status_code == 200, offline.json
    assert saved(app) == [("My own building", None, None)]

    requests_before = len(service["requests"])
    renamed = _put(
        client,
        path,
        json={**PAYLOAD, "label": "Renamed", "addressText": "My own building"},
    )
    assert renamed.status_code == 200, renamed.json
    assert saved(app) == [("My own building", None, None)]
    assert len(service["requests"]) == requests_before

    service["error"] = None
    changed = _put(client, path, json=PAYLOAD)
    assert changed.status_code == 200, changed.json
    assert saved(app) == [("MI Road", Decimal("26.923932"), Decimal("75.826865"))]


def test_other_customer_cannot_geocode_or_change_address(app, client, customer, service):
    address_id = _create_address(app, customer)
    _create_user(app, email="other@example.test")
    other = app.test_client()
    _login(other, email="other@example.test")
    response = _put(other, f"/api/customer/addresses/{address_id}", json=PAYLOAD)
    assert response.status_code == 404
    assert service["requests"] == []


def test_lookup_uses_locality_from_address_without_commas(app, client, customer, service):
    locality = result(
        latitude="26.872802",
        longitude="75.799220",
        display_name="Gandhi Nagar, Jaipur, Rajasthan, India",
        address={"suburb": "Gandhi Nagar", "city": "Jaipur", "state": "Rajasthan"},
    )
    service["results"] = lambda query: [locality] if query.startswith("Gandhi Nagar,") else []
    response = _post(
        client,
        "/api/customer/addresses",
        json={**PAYLOAD, "addressText": "Multi Story Gandhi Nagar"},
    )
    assert response.status_code == 201, response.json
    assert saved(app) == [("Multi Story Gandhi Nagar", Decimal("26.872802"), Decimal("75.799220"))]
    assert [query for query, _ in service["requests"]] == [
        "Multi Story Gandhi Nagar, Jaipur, Rajasthan",
        "Gandhi Nagar, Jaipur, Rajasthan",
    ]


@pytest.mark.parametrize("delivery_type", ["EXPRESS", "SAVER"])
def test_orders_to_address_without_coordinates(app, client, customer, service, delivery_type):
    service["results"] = []
    known = _create_address(app, customer, label="Known", is_default=False)
    created = _post(
        client,
        "/api/customer/addresses",
        json={**PAYLOAD, "addressText": "Behind my uncle's blue house"},
    )
    assert created.status_code == 201, created.json
    address_id = created.json["address"]["id"]

    with app.app_context():
        restaurant = db.session.execute(db.select(Restaurant)).scalar_one()
        menu = (
            db.session.execute(db.select(MenuItem).where(MenuItem.is_available == true()))
            .scalars()
            .first()
        )
        restaurant_id, menu_id = restaurant.id, menu.id

    orders = []
    for selected in [known, address_id, address_id, known]:
        added = _add_to_cart(client, restaurant_id, menu_id)
        assert added.status_code in (200, 201), added.json
        preview = _post(client, "/api/batches/check", json={"addressId": selected})
        assert preview.status_code == 200, preview.json
        if selected == address_id:
            assert preview.json["saver"]["willJoinBatch"] is False
        placed = _place_order(client, selected, delivery_type)
        assert placed.status_code == 201, placed.json
        orders.append(placed.json["order"])

    with app.app_context():
        rows = [
            db.session.execute(
                db.select(CustomerOrder).where(CustomerOrder.order_number == order["orderNumber"])
            ).scalar_one()
            for order in orders
        ]
        trips = [
            db.session.execute(
                db.select(TripOrder.trip_id).where(TripOrder.order_id == row.id)
            ).scalar_one()
            for row in rows
        ]
        for row in rows[1:3]:
            assert row.delivery_address_snapshot == "Behind my uncle's blue house"
            assert (row.delivery_latitude, row.delivery_longitude) == (None, None)
        assert trips[1] != trips[0]
        assert trips[2] not in (trips[0], trips[1])
        assert trips[3] not in (trips[1], trips[2])
        if delivery_type == "SAVER":
            assert trips[3] == trips[0]

        trip = db.session.get(DeliveryTrip, trips[1])
        payload = rider._trip_payloads([trip])[0]
        assert payload["orders"][0]["latitude"] is None
        assert payload["orders"][0]["longitude"] is None
        assert payload["orders"][0]["deliveryAddress"] == "Behind my uncle's blue house"


def test_database_before_migration_saves_with_city_location(
    app, client, customer, service, monkeypatch
):
    monkeypatch.setattr(
        "backend.app.customer_addresses._supports_addresses_without_coordinates",
        lambda: False,
    )
    city = result(
        latitude="26.915458",
        longitude="75.818982",
        addresstype="city",
        type="city",
        place_rank=16,
        name="Jaipur",
        display_name="Jaipur, Rajasthan, India",
        address={"city": "Jaipur", "state": "Rajasthan"},
    )
    service["results"] = lambda query: [city] if query == "Jaipur, Rajasthan" else []
    response = _post(
        client,
        "/api/customer/addresses",
        json={**PAYLOAD, "addressText": "My custom house"},
    )
    assert response.status_code == 201, response.json
    assert saved(app) == [("My custom house", Decimal("26.915458"), Decimal("75.818982"))]

    service["error"] = URLError("offline")
    failed = _post(
        client,
        "/api/customer/addresses",
        json={**PAYLOAD, "label": "Offline", "city": "Udaipur"},
    )
    assert failed.status_code == 503
    assert len(saved(app)) == 1
