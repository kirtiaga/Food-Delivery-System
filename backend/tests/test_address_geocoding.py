import json
from decimal import Decimal
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

import pytest

from backend.app import geocoding
from backend.app.extensions import db
from backend.app.models import CustomerAddress
from backend.tests.test_ordering import (
    _create_address,
    _create_restaurant,
    _create_user,
    _login,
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
def test_unusable_lookup_does_not_save_address(app, client, customer, service, results):
    service["results"] = results
    response = _post(client, "/api/customer/addresses", json=PAYLOAD)
    assert response.status_code == 400, response.json
    assert response.json["error"] == geocoding.NOT_FOUND_MESSAGE
    assert saved(app) == []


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
    assert response.status_code == 503
    assert response.json["error"] == geocoding.UNAVAILABLE_MESSAGE
    assert saved(app) == []

    manual = _post(
        client,
        "/api/customer/addresses",
        json={**PAYLOAD, "latitude": 26.9, "longitude": 75.8},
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
    failed = _put(client, path, json=PAYLOAD)
    assert failed.status_code == 503
    assert saved(app)[0] == original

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
