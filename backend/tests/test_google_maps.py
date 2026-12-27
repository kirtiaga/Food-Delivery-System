import json
from decimal import Decimal
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

import pytest

from backend.app import google_maps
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


def components(city="Jaipur", state="Rajasthan", country="IN"):
    return [
        {"longText": city, "shortText": city, "types": ["locality", "political"]},
        {"longText": state, "shortText": state, "types": ["administrative_area_level_1"]},
        {
            "longText": "India" if country == "IN" else "Other",
            "shortText": country,
            "types": ["country"],
        },
    ]


def geocode_result(types=None, city="Jaipur", state="Rajasthan"):
    return {
        "address_components": [
            {"long_name": c["longText"], "short_name": c["shortText"], "types": c["types"]}
            for c in components(city, state)
        ],
        "geometry": {"location": {"lat": 26.885, "lng": 75.805}},
        "types": types or ["premise"],
    }


@pytest.fixture
def google(app, client, monkeypatch):
    app.config.update(
        GOOGLE_MAPS_SERVER_API_KEY="server-test-key",
        GOOGLE_MAPS_BROWSER_API_KEY="browser-test-key",
    )
    google_maps._requests.clear()
    state = {
        "calls": [],
        "geocode": [geocode_result()],
        "places": [],
        "error": False,
        "status": None,
        "country": "IN",
    }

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
        url = urlsplit(request.full_url)
        body = json.loads(request.data) if request.data else None
        state["calls"].append(
            {
                "url": request.full_url,
                "path": url.path,
                "query": parse_qs(url.query),
                "body": body,
                "key": request.get_header("X-goog-api-key"),
            }
        )
        if state["error"]:
            raise URLError("offline")
        if url.path.endswith("/geocode/json"):
            if state["status"]:
                return Response({"status": state["status"]})
            results = state["geocode"]
            return Response({"status": "OK" if results else "ZERO_RESULTS", "results": results})
        if url.path.endswith("places:autocomplete"):
            return Response(
                {
                    "suggestions": [
                        {
                            "placePrediction": {
                                "placeId": "place_123",
                                "text": {"text": "Multi Story Gandhi Nagar, Jaipur"},
                                "structuredFormat": {
                                    "mainText": {"text": "Multi Story Gandhi Nagar"},
                                    "secondaryText": {"text": "Jaipur, Rajasthan"},
                                },
                            }
                        }
                    ]
                }
            )
        if url.path.endswith("places:searchText"):
            return Response({"places": state["places"]})
        if url.path == "/v1/places/place_123":
            return Response(
                {
                    "id": "place_123",
                    "displayName": {"text": "Multi Story Gandhi Nagar"},
                    "formattedAddress": "Gandhi Nagar, Jaipur, Rajasthan 302015, India",
                    "addressComponents": components(country=state["country"]),
                    "location": {"latitude": 26.885, "longitude": 75.805},
                }
            )
        raise AssertionError(request.full_url)

    monkeypatch.setattr(google_maps, "urlopen", urlopen)
    _create_restaurant(app)
    state["customer"] = _create_user(app)
    _login(client)
    yield state
    google_maps._requests.clear()


PAYLOAD = {
    "label": "Friend",
    "addressText": "Multi Story Gandhi Nagar",
    "city": "Jaipur",
    "stateProvince": "Rajasthan",
}


def test_config_exposes_only_browser_key(app, client, google):
    response = client.get("/api/customer/maps/config")
    assert response.status_code == 200
    assert response.json == {"enabled": True, "browserKey": "browser-test-key"}
    assert "server-test-key" not in response.get_data(as_text=True)

    app.config["GOOGLE_MAPS_BROWSER_API_KEY"] = ""
    assert client.get("/api/customer/maps/config").json["enabled"] is False


def test_suggestions_and_selected_place(client, google):
    response = _post(
        client,
        "/api/customer/maps/suggestions",
        json={
            "input": "Multi Story",
            "city": "Jaipur",
            "stateProvince": "Rajasthan",
            "sessionToken": "session-1",
        },
    )
    assert response.status_code == 200
    assert response.json["suggestions"] == [
        {
            "placeId": "place_123",
            "mainText": "Multi Story Gandhi Nagar",
            "secondaryText": "Jaipur, Rajasthan",
        }
    ]
    call = google["calls"][0]
    assert call["body"]["input"] == "Multi Story, Jaipur, Rajasthan"
    assert call["body"]["includedRegionCodes"] == ["in"]
    assert call["key"] == "server-test-key"

    details = _post(
        client,
        "/api/customer/maps/place",
        json={
            "placeId": "place_123",
            "sessionToken": "session-1",
            "city": "Jaipur",
            "stateProvince": "Rajasthan",
        },
    )
    assert details.status_code == 200
    assert details.json["place"] == {
        "addressText": "Multi Story Gandhi Nagar, Gandhi Nagar",
        "city": "Jaipur",
        "stateProvince": "Rajasthan",
        "latitude": 26.885,
        "longitude": 75.805,
    }
    assert google["calls"][-1]["query"]["sessionToken"] == ["session-1"]

    google["country"] = "US"
    outside = _post(
        client,
        "/api/customer/maps/place",
        json={"placeId": "place_123", "sessionToken": "session-1"},
    )
    assert outside.status_code == 400


def test_save_and_edit_with_google_and_map_pin(app, client, google):
    created = _post(client, "/api/customer/addresses", json=PAYLOAD)
    assert created.status_code == 201, created.json
    address_id = created.json["address"]["id"]

    located = _post(
        client,
        "/api/customer/maps/locate",
        json={**PAYLOAD, "addressId": address_id},
    )
    assert located.status_code == 200
    assert located.json["saved"] is True
    assert len(google["calls"]) == 1

    updated = _put(
        client,
        f"/api/customer/addresses/{address_id}",
        json={**PAYLOAD, "latitude": 26.886, "longitude": 75.806},
    )
    assert updated.status_code == 200
    with app.app_context():
        address = db.session.get(CustomerAddress, address_id)
        assert address.latitude == Decimal("26.886000")
        assert address.longitude == Decimal("75.806000")
    assert len(google["calls"]) == 1


def test_place_search_fallback_and_city_center_for_map(app, client, google):
    google["geocode"] = [geocode_result(types=["locality", "political"])]
    google["places"] = [
        {
            "location": {"latitude": 26.88, "longitude": 75.80},
            "addressComponents": components(),
            "types": ["apartment_complex"],
        }
    ]
    saved = _post(client, "/api/customer/addresses", json=PAYLOAD)
    assert saved.status_code == 201

    google["places"] = [
        {
            "location": {"latitude": 28.61, "longitude": 77.20},
            "addressComponents": components("Delhi", "Delhi"),
            "types": ["premise"],
        }
    ]
    custom = _post(client, "/api/customer/addresses", json={**PAYLOAD, "label": "Other"})
    assert custom.status_code == 201, custom.json
    with client.application.app_context():
        address = db.session.get(CustomerAddress, custom.json["address"]["id"])
        assert address.address_text == PAYLOAD["addressText"]
        assert (address.latitude, address.longitude) == (None, None)
    custom_location = _post(
        client,
        "/api/customer/maps/locate",
        json={**PAYLOAD, "addressId": custom.json["address"]["id"]},
    )
    assert custom_location.status_code == 200
    assert custom_location.json["saved"] is False

    located = _post(client, "/api/customer/maps/locate", json=PAYLOAD)
    assert located.status_code == 200
    assert located.json["selected"] is False
    assert located.json["location"] == {"latitude": 26.885, "longitude": 75.805}


def test_validation_authorization_and_failures(app, client, google):
    anonymous = app.test_client()
    assert anonymous.get("/api/customer/maps/config").status_code == 401
    assert anonymous.post("/api/customer/maps/suggestions", json={}).status_code == 401

    _create_user(app, role="RIDER")
    rider = app.test_client()
    _login(rider, role="RIDER")
    assert rider.get("/api/customer/maps/config").status_code == 403

    invalid = _post(
        client,
        "/api/customer/maps/place",
        json={"placeId": "../other", "sessionToken": "session-1"},
    )
    assert invalid.status_code == 400
    short = _post(
        client,
        "/api/customer/maps/suggestions",
        json={"input": "ab", "sessionToken": "session-1"},
    )
    assert short.status_code == 400

    address_id = _create_address(app, google["customer"])
    _create_user(app, email="other@example.test")
    other = app.test_client()
    _login(other, email="other@example.test")
    denied = _post(
        other,
        "/api/customer/maps/locate",
        json={**PAYLOAD, "addressId": address_id},
    )
    assert denied.status_code == 404
    assert google["calls"] == []

    google["status"] = "REQUEST_DENIED"
    denied_key = _post(client, "/api/customer/addresses", json=PAYLOAD)
    assert denied_key.status_code == 201
    with client.application.app_context():
        address = db.session.get(CustomerAddress, denied_key.json["address"]["id"])
        assert (address.latitude, address.longitude) == (None, None)

    google["status"] = None
    google["error"] = True
    failed = _post(
        client,
        "/api/customer/maps/suggestions",
        json={"input": "Gandhi Nagar", "sessionToken": "session-1"},
    )
    assert failed.status_code == 503
    fallback = _post(client, "/api/customer/maps/locate", json=PAYLOAD)
    assert fallback.status_code == 200
    assert fallback.json["selected"] is False
    assert fallback.json["country"] is True


def test_search_rate_limit(client, google, monkeypatch):
    monkeypatch.setattr(google_maps, "_limit", lambda customer_id: False)
    response = _post(
        client,
        "/api/customer/maps/suggestions",
        json={"input": "Gandhi Nagar", "sessionToken": "session-1"},
    )
    assert response.status_code == 429
    assert google["calls"] == []
