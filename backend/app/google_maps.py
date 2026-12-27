import json
import math
import re
import threading
import time
from collections import defaultdict, deque
from decimal import Decimal
from http.client import HTTPException
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from flask import Blueprint, current_app, jsonify
from sqlalchemy import true

from .authorization import customer_required
from .extensions import db
from .geocoding import UNAVAILABLE_MESSAGE, GeocodingError
from .models import City, CustomerAddress, User
from .order_support import _error, _json_object, _positive_id

GOOGLE_NOT_FOUND_MESSAGE = (
    "We could not find this delivery address."
    " Select a suggestion or choose a location on the map."
)
BROAD_TYPES = {
    "country",
    "administrative_area_level_1",
    "administrative_area_level_2",
    "locality",
    "postal_code",
    "postal_town",
}
TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,36}$")
PLACE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,300}$")

google_maps_blueprint = Blueprint("google_maps", __name__)
_rate_lock = threading.Lock()
_requests: dict[int, deque[float]] = defaultdict(deque)


def _config(name: str) -> str:
    return str(current_app.config.get(name) or "").strip()


def google_maps_enabled() -> bool:
    return bool(_config("GOOGLE_MAPS_SERVER_API_KEY") and _config("GOOGLE_MAPS_BROWSER_API_KEY"))


def _normalize(value: object) -> str:
    return " ".join(str(value or "").casefold().split())


def _request(url: str, *, body: dict | None = None, fields: str | None = None) -> dict:
    headers = {"Accept": "application/json"}
    data = None
    if url.startswith("https://places.googleapis.com/"):
        headers["X-Goog-Api-Key"] = _config("GOOGLE_MAPS_SERVER_API_KEY")
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    if fields:
        headers["X-Goog-FieldMask"] = fields
    try:
        request = Request(url, data=data, headers=headers)
        with urlopen(request, timeout=8) as response:
            result = json.loads(response.read(1_000_000))
        if not isinstance(result, dict):
            raise ValueError("Unexpected Google Maps response.")
        return result
    except (OSError, HTTPException, ValueError) as error:
        current_app.logger.warning("Google Maps request failed (%s).", type(error).__name__)
        raise GeocodingError(UNAVAILABLE_MESSAGE, 503) from None


def _point(latitude: object, longitude: object) -> tuple[Decimal, Decimal] | None:
    if isinstance(latitude, bool) or isinstance(longitude, bool):
        return None
    try:
        lat = float(latitude)  # type: ignore[arg-type]
        lng = float(longitude)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if not math.isfinite(lat) or not math.isfinite(lng):
        return None
    if -90 <= lat <= 90 and -180 <= lng <= 180:
        return Decimal(str(latitude)), Decimal(str(longitude))
    return None


def _components(raw: object) -> list[dict]:
    components = []
    if not isinstance(raw, list):
        return components
    for item in raw:
        if not isinstance(item, dict):
            continue
        name = item.get("longText", item.get("long_name", ""))
        short = item.get("shortText", item.get("short_name", ""))
        types = item.get("types", [])
        if isinstance(name, str) and isinstance(types, list):
            components.append(
                {
                    "name": name,
                    "short": short if isinstance(short, str) else "",
                    "types": [value for value in types if isinstance(value, str)],
                }
            )
    return components


def _component(components: list[dict], *types: str) -> str:
    for kind in types:
        for component in components:
            if kind in component["types"] and component["name"]:
                return component["name"]
    return ""


def _names(components: list[dict]) -> set[str]:
    names: set[str] = set()
    for component in components:
        names.add(_normalize(component["name"]))
        names.add(_normalize(component["short"]))
    names.discard("")
    return names


def _in_india(components: list[dict]) -> bool:
    return any(
        "country" in component["types"] and component["short"].upper() == "IN"
        for component in components
    )


def _matches(components: list[dict], city: str, state: str) -> bool:
    if not _in_india(components):
        return False
    names = _names(components)
    returned_state = _component(components, "administrative_area_level_1")
    state_matches = not returned_state or _normalize(returned_state) == _normalize(state)
    # Google may name the union territory "National Capital Territory of Delhi".
    if _normalize(state) == "delhi" and _normalize(returned_state) in {
        "delhi",
        "national capital territory of delhi",
    }:
        state_matches = True
    return _normalize(city) in names and state_matches


def _geocode(address: str) -> list[dict]:
    params = urlencode(
        {
            "address": address,
            "components": "country:IN",
            "language": "en",
            "region": "in",
            "key": _config("GOOGLE_MAPS_SERVER_API_KEY"),
        }
    )
    data = _request(f"https://maps.googleapis.com/maps/api/geocode/json?{params}")
    status = data.get("status")
    if status == "ZERO_RESULTS":
        return []
    results = data.get("results")
    if status != "OK" or not isinstance(results, list):
        current_app.logger.warning("Google geocoding returned an unsuccessful status.")
        raise GeocodingError(UNAVAILABLE_MESSAGE, 503)
    return [result for result in results if isinstance(result, dict)]


def _geocode_point(result: dict) -> tuple[Decimal, Decimal] | None:
    geometry = result.get("geometry")
    location = geometry.get("location") if isinstance(geometry, dict) else None
    if not isinstance(location, dict):
        return None
    return _point(location.get("lat"), location.get("lng"))


def _specific(types: object) -> bool:
    return isinstance(types, list) and not any(kind in BROAD_TYPES for kind in types)


def google_geocode(address: str, city: str, state: str) -> tuple[Decimal, Decimal]:
    from .geocoding_store import location as located

    query = ", ".join([address, city, state])
    for result in _geocode(query):
        components = _components(result.get("address_components"))
        point = _geocode_point(result)
        if point and _specific(result.get("types")) and _matches(components, city, state):
            geometry = result.get("geometry") or {}
            types = set(result.get("types") or [])
            building = bool(
                types
                & {"street_address", "premise", "subpremise", "establishment", "point_of_interest"}
            )
            approximate = (
                bool(result.get("partial_match"))
                or geometry.get("location_type") == "APPROXIMATE"
                or (geometry.get("location_type") == "GEOMETRIC_CENTER" and not building)
                or (
                    bool(types & {"sublocality", "sublocality_level_1", "neighborhood", "route"})
                    and not building
                )
            )
            return located(point, "APPROXIMATE" if approximate else "EXACT")

    # Named buildings and apartments are often listed as places rather than street addresses.
    data = _request(
        "https://places.googleapis.com/v1/places:searchText",
        body={
            "textQuery": query,
            "languageCode": "en",
            "regionCode": "IN",
            "pageSize": 5,
        },
        fields="places.location,places.addressComponents,places.types",
    )
    places = data.get("places", [])
    if isinstance(places, list):
        for place in places:
            if not isinstance(place, dict):
                continue
            location = place.get("location")
            if not isinstance(location, dict):
                continue
            point = _point(location.get("latitude"), location.get("longitude"))
            components = _components(place.get("addressComponents"))
            if point and _specific(place.get("types")) and _matches(components, city, state):
                return point
    from .geocoding import partial_addresses

    for partial in partial_addresses(address, city, state):
        for result in _geocode(", ".join([partial, city, state])):
            components = _components(result.get("address_components"))
            point = _geocode_point(result)
            if (
                point
                and _specific(result.get("types"))
                and _matches(components, city, state)
                and _normalize(partial) in _normalize(result.get("formatted_address"))
            ):
                return located(point, "APPROXIMATE")
    raise GeocodingError(GOOGLE_NOT_FOUND_MESSAGE, 400)


def google_city(city: str, state: str) -> tuple[Decimal, Decimal] | None:
    for result in _geocode(", ".join([city, state])):
        point = _geocode_point(result)
        if point and _matches(_components(result.get("address_components")), city, state):
            return point
    return None


def _text(payload: dict, name: str, maximum: int, *, required: bool = True) -> str | None:
    value = payload.get(name, "")
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if len(value) > maximum or (required and not value):
        return None
    return value


def _limit(customer_id: int) -> bool:
    now = time.monotonic()
    with _rate_lock:
        if len(_requests) > 1000:
            for key in list(_requests):
                if not _requests[key] or now - _requests[key][-1] >= 60:
                    del _requests[key]
        queue = _requests[customer_id]
        while queue and now - queue[0] >= 60:
            queue.popleft()
        if len(queue) >= 120:
            return False
        queue.append(now)
        return True


def _begin(customer: User):
    payload = _json_object()
    if payload is None:
        return None, _error("A JSON object is required.", 400)
    if not google_maps_enabled():
        return None, _error(UNAVAILABLE_MESSAGE, 503)
    if not _limit(customer.id):
        return None, _error("Too many address searches. Please wait a moment and try again.", 429)
    return payload, None


def _location(point: tuple[Decimal, Decimal]) -> dict:
    result = {"latitude": float(point[0]), "longitude": float(point[1])}
    precision = getattr(point, "precision", None)
    if precision in {"EXACT", "APPROXIMATE"}:
        result["locationPrecision"] = precision
    return result


@google_maps_blueprint.get("/maps/config")
@customer_required
def maps_config(customer: User):
    enabled = google_maps_enabled()
    response = jsonify(
        enabled=enabled,
        browserKey=_config("GOOGLE_MAPS_BROWSER_API_KEY") if enabled else "",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@google_maps_blueprint.post("/maps/suggestions")
@customer_required
def suggestions(customer: User):
    payload, error = _begin(customer)
    if error:
        return error
    assert payload is not None
    query = _text(payload, "input", 500)
    city = _text(payload, "city", 100, required=False)
    state = _text(payload, "stateProvince", 100, required=False)
    token = payload.get("sessionToken")
    if (
        query is None
        or len(query) < 3
        or city is None
        or state is None
        or not isinstance(token, str)
        or not TOKEN_PATTERN.fullmatch(token)
    ):
        return _error("Enter a valid address to search.", 400)
    parts = [query]
    for part in (city, state):
        if part and _normalize(part) not in _normalize(", ".join(parts)):
            parts.append(part)
    db.session.rollback()
    try:
        data = _request(
            "https://places.googleapis.com/v1/places:autocomplete",
            body={
                "input": ", ".join(parts),
                "includedRegionCodes": ["in"],
                "languageCode": "en",
                "regionCode": "in",
                "sessionToken": token,
            },
        )
    except GeocodingError as failure:
        return _error(failure.message, failure.status)
    output = []
    raw = data.get("suggestions", [])
    for suggestion in raw if isinstance(raw, list) else []:
        prediction = suggestion.get("placePrediction") if isinstance(suggestion, dict) else None
        if not isinstance(prediction, dict):
            continue
        place_id = prediction.get("placeId")
        if not isinstance(place_id, str) or not PLACE_PATTERN.fullmatch(place_id):
            continue
        structured = prediction.get("structuredFormat") or {}
        if not isinstance(structured, dict):
            structured = {}

        def text_of(value: object) -> str:
            if isinstance(value, dict) and isinstance(value.get("text"), str):
                return value["text"]
            return ""

        full = text_of(prediction.get("text"))
        main = text_of(structured.get("mainText")) or full
        if main:
            output.append(
                {
                    "placeId": place_id,
                    "mainText": main,
                    "secondaryText": text_of(structured.get("secondaryText")),
                }
            )
    return jsonify(suggestions=output)


@google_maps_blueprint.post("/maps/place")
@customer_required
def place_details(customer: User):
    payload, error = _begin(customer)
    if error:
        return error
    assert payload is not None
    place_id = payload.get("placeId")
    token = payload.get("sessionToken")
    city = _text(payload, "city", 100, required=False)
    state = _text(payload, "stateProvince", 100, required=False)
    if (
        not isinstance(place_id, str)
        or not PLACE_PATTERN.fullmatch(place_id)
        or not isinstance(token, str)
        or not TOKEN_PATTERN.fullmatch(token)
        or city is None
        or state is None
    ):
        return _error("Select a valid address suggestion.", 400)
    db.session.rollback()
    try:
        data = _request(
            f"https://places.googleapis.com/v1/places/{place_id}?"
            + urlencode({"languageCode": "en", "sessionToken": token}),
            fields="id,displayName,formattedAddress,addressComponents,location",
        )
    except GeocodingError as failure:
        return _error(failure.message, failure.status)

    components = _components(data.get("addressComponents"))
    location = data.get("location")
    point = (
        _point(location.get("latitude"), location.get("longitude"))
        if isinstance(location, dict)
        else None
    )
    if point is None or not _in_india(components):
        return _error("Select a delivery location in India.", 400)

    selected_city = (
        city
        if city and _normalize(city) in _names(components)
        else _component(
            components,
            "locality",
            "postal_town",
            "administrative_area_level_3",
            "administrative_area_level_2",
        )
    )
    selected_state = _component(components, "administrative_area_level_1")
    if state and selected_city and _matches(components, selected_city, state):
        selected_state = state
    if not selected_state:
        selected_state = state

    display = data.get("displayName")
    name = display.get("text", "") if isinstance(display, dict) else ""
    formatted = data.get("formattedAddress", "")
    formatted = formatted if isinstance(formatted, str) else ""
    parts: list[str] = []
    if isinstance(name, str) and name.strip():
        parts.append(name.strip())
    stop_names = {
        _normalize(selected_city),
        _normalize(selected_state),
        "india",
    }
    for part in formatted.split(","):
        part = part.strip()
        normalized = _normalize(part)
        if not part:
            continue
        if normalized in stop_names:
            break
        if selected_state and re.fullmatch(
            re.escape(_normalize(selected_state)) + r"\s+\d{6}", normalized
        ):
            break
        if not any(normalized == _normalize(existing) for existing in parts):
            parts.append(part)
    address_text = ", ".join(parts) or formatted or selected_city
    return jsonify(
        place={
            "addressText": address_text[:500],
            "city": (selected_city or city)[:100],
            "stateProvince": selected_state[:100],
            **_location(point),
        }
    )


@google_maps_blueprint.post("/maps/locate")
@customer_required
def locate(customer: User):
    payload, error = _begin(customer)
    if error:
        return error
    assert payload is not None
    address_text = _text(payload, "addressText", 500, required=False)
    city = _text(payload, "city", 100, required=False)
    state = _text(payload, "stateProvince", 100, required=False)
    if address_text is None or city is None or state is None:
        return _error("Enter a valid address to search.", 400)

    if payload.get("addressId") is not None:
        address_id = _positive_id(payload.get("addressId"))
        address = (
            db.session.execute(
                db.select(CustomerAddress).where(
                    CustomerAddress.id == address_id,
                    CustomerAddress.customer_user_id == customer.id,
                    CustomerAddress.is_active == true(),
                )
            ).scalar_one_or_none()
            if address_id is not None
            else None
        )
        if address is None:
            return _error("Address not found.", 404)
        saved_city = db.session.get(City, address.city_id)
        if (
            saved_city is not None
            and address.latitude is not None
            and address.longitude is not None
            and address_text == address.address_text
            and _normalize(city) == _normalize(saved_city.name)
            and _normalize(state) == _normalize(saved_city.state_province)
        ):
            return jsonify(
                location={
                    "latitude": float(address.latitude),
                    "longitude": float(address.longitude),
                    **(
                        {"locationPrecision": address.location_precision}
                        if address.location_precision in {"EXACT", "APPROXIMATE"}
                        else {}
                    ),
                },
                selected=True,
                saved=True,
            )

    db.session.rollback()
    if address_text and city and state:
        try:
            point = google_geocode(address_text, city, state)
            return jsonify(location=_location(point), selected=True, saved=False)
        except GeocodingError:
            pass
    if city:
        try:
            for result in _geocode(", ".join(part for part in (city, state) if part)):
                point = _geocode_point(result)
                if point and _in_india(_components(result.get("address_components"))):
                    return jsonify(location=_location(point), selected=False, saved=False)
        except GeocodingError:
            pass
    return jsonify(
        location={"latitude": 22.9734, "longitude": 78.6569},
        selected=False,
        saved=False,
        country=True,
    )
