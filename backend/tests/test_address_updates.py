from backend.app.extensions import db
from backend.app.geocoding import NOT_FOUND_MESSAGE, GeocodingError
from backend.app.models import CustomerAddress
from backend.tests.test_ordering import (
    _create_address,
    _create_restaurant,
    _create_user,
    _csrf_headers,
    _login,
)


def test_address_update_preserves_location_only_for_unchanged_address(app, client, monkeypatch):
    _create_restaurant(app)
    customer = _create_user(app)
    address_id = _create_address(app, customer)
    _login(client, role="CUSTOMER")
    original = client.get("/api/customer/addresses").json["addresses"][0]
    with app.app_context():
        address = db.session.get(CustomerAddress, address_id)
        coordinates = (address.latitude, address.longitude)

    payload = {
        "label": "Renamed",
        "addressText": original["addressText"],
        "city": original["city"],
        "stateProvince": original["stateProvince"],
        "isDefault": True,
    }
    path = f"/api/customer/addresses/{address_id}"
    response = client.put(path, json=payload, headers=_csrf_headers(client))
    assert response.status_code == 200, response.json
    assert response.json["address"]["label"] == "Renamed"
    assert response.json["address"]["isDefault"] is True
    assert "latitude" not in response.json["address"]

    def not_found(address, city, state):
        raise GeocodingError(NOT_FOUND_MESSAGE, 400)

    monkeypatch.setattr("backend.app.customer_addresses.geocode_address", not_found)
    changed = {**payload, "addressText": "99 Different Road"}
    partial = {**payload, "latitude": 10}
    response = client.put(path, json=partial, headers=_csrf_headers(client))
    assert response.status_code == 400

    with app.app_context():
        address = db.session.get(CustomerAddress, address_id)
        assert (address.latitude, address.longitude) == coordinates
        assert address.address_text == original["addressText"]

    response = client.put(path, json=changed, headers=_csrf_headers(client))
    assert response.status_code == 200, response.json
    with app.app_context():
        address = db.session.get(CustomerAddress, address_id)
        assert (address.latitude, address.longitude) == (None, None)
        assert address.address_text == "99 Different Road"

    response = client.put(
        path,
        json={**changed, "latitude": 10, "longitude": 20},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 200, response.json
    assert response.json["address"]["addressText"] == "99 Different Road"


def test_customer_cannot_update_another_customers_address(app, client):
    _create_restaurant(app)
    customer = _create_user(app)
    address_id = _create_address(app, customer)
    _create_user(app, email="other@example.test")
    _login(client, email="other@example.test")
    response = client.put(
        f"/api/customer/addresses/{address_id}",
        json={"label": "Other"},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 404
