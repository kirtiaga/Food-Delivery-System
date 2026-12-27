import json
import re
import threading
import time
from collections import OrderedDict
from decimal import Decimal, InvalidOperation
from http.client import HTTPException
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from . import geocoding_store

DEFAULT_GEOCODING_URL = "https://nominatim.openstreetmap.org/search"
UNAVAILABLE_MESSAGE = "Address lookup is currently unavailable. Please try again later."
NOT_FOUND_MESSAGE = (
    "We could not find this delivery address. Add a street name or nearby landmark and try again."
)
CACHE_LIMIT = 512
CACHE_SECONDS = 24 * 60 * 60
BROAD_TYPES = {
    "continent",
    "country",
    "state",
    "region",
    "province",
    "state_district",
    "county",
    "district",
    "city",
    "town",
    "municipality",
    "postcode",
}

LOCALITY_TYPES = {"suburb", "neighbourhood", "quarter", "borough", "village", "hamlet"}

_lock = threading.Lock()
_last_request = 0.0
_cache: OrderedDict[tuple[str, str], tuple[float, tuple[Decimal, Decimal] | None]] = OrderedDict()


class GeocodingError(Exception):
    def __init__(self, message: str, status: int):
        super().__init__(message)
        self.message = message
        self.status = status


def _normalize(value: object) -> str:
    return " ".join(str(value).casefold().split())


def _request(url: str, query: str) -> list:
    global _last_request
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise GeocodingError(UNAVAILABLE_MESSAGE, 503)

    if not _lock.acquire(timeout=15):
        raise GeocodingError(UNAVAILABLE_MESSAGE, 503)
    try:
        wait = 1.0 - (time.monotonic() - _last_request)
        if wait > 0:
            time.sleep(wait)
        geocoding_store.wait_for_request(url)
        _last_request = time.monotonic()
        params = urlencode(
            {
                "q": query,
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": 5,
                "countrycodes": "in",
            }
        )
        separator = "&" if parsed.query else "?"
        request = Request(
            f"{url}{separator}{params}",
            headers={
                "User-Agent": "FoodDeliverySystem/1.0 (customer delivery address lookup)",
                "Accept": "application/json",
            },
        )
        with urlopen(request, timeout=8) as response:
            data = json.loads(response.read(1_000_000))
        if not isinstance(data, list):
            raise ValueError("Unexpected geocoding response.")
        return data
    except (OSError, HTTPException, ValueError, SQLAlchemyError) as error:
        current_app.logger.warning("Address lookup failed (%s).", type(error).__name__)
        raise GeocodingError(UNAVAILABLE_MESSAGE, 503) from None
    finally:
        _lock.release()


def _coordinates(results: list, city: str, state: str) -> tuple[Decimal, Decimal] | None:
    expected_city = _normalize(city)
    expected_state = _normalize(state)
    for result in results:
        if not isinstance(result, dict):
            continue
        if result.get("addresstype") in BROAD_TYPES or result.get("type") in BROAD_TYPES:
            continue
        rank = result.get("place_rank")
        if isinstance(rank, int) and rank < 19:
            continue
        address = result.get("address")
        if not isinstance(address, dict):
            continue
        returned_state = address.get("state")
        if returned_state and _normalize(returned_state) != expected_state:
            continue
        places = {_normalize(value) for value in address.values() if isinstance(value, str)}
        places.update(_normalize(part) for part in str(result.get("display_name") or "").split(","))
        if expected_city not in places:
            continue
        try:
            latitude = Decimal(str(result["lat"]))
            longitude = Decimal(str(result["lon"]))
        except (KeyError, InvalidOperation, ValueError):
            continue
        if (
            latitude.is_finite()
            and longitude.is_finite()
            and -90 <= latitude <= 90
            and -180 <= longitude <= 180
        ):
            if result.get("addresstype") in LOCALITY_TYPES:
                return geocoding_store.Location(latitude, longitude, "APPROXIMATE")
            return latitude, longitude
    return None


def partial_addresses(address: str, city: str, state: str) -> list[str]:
    """Return shorter locality descriptions, such as 'Gandhi Nagar' from a building address."""
    broad = {_normalize(city), _normalize(state), "india"}
    candidates: list[str] = []
    parts = [part.strip() for part in re.split(r"[,\n]", address) if part.strip()]
    for part in reversed(parts):
        if _normalize(part) in broad:
            continue
        words = part.split()
        without_number = list(words)
        while without_number and any(character.isdigit() for character in without_number[0]):
            without_number.pop(0)
        options = []
        if without_number != words and without_number:
            options.append(" ".join(without_number))
        if len(words) > 2:
            options.append(" ".join(words[-2:]))
        if len(words) > 3:
            options.append(" ".join(words[-3:]))
        if len(parts) > 3:
            options.append(part)
        for option in options:
            normalized = _normalize(option)
            if (
                normalized not in broad
                and normalized != _normalize(address)
                and all(_normalize(existing) != normalized for existing in candidates)
            ):
                candidates.append(option)
    return candidates[:2]


def geocode_address(address: str, city: str, state: str) -> tuple[Decimal, Decimal]:
    from .google_maps import google_geocode, google_maps_enabled

    if google_maps_enabled():
        return google_geocode(address, city, state)

    url = str(current_app.config.get("GEOCODING_URL") or "").strip()
    if not url:
        raise GeocodingError(UNAVAILABLE_MESSAGE, 503)

    key = (url, _normalize(f"{address}\n{city}\n{state}"))
    now = time.monotonic()
    cached = _cache.get(key)
    if cached is not None:
        if now - cached[0] < CACHE_SECONDS:
            _cache.move_to_end(key)
            if cached[1] is None:
                raise GeocodingError(NOT_FOUND_MESSAGE, 400)
            return cached[1]
        _cache.pop(key, None)

    shared_found, shared_location = geocoding_store.read_cache(key)
    if shared_found:
        _remember(key, shared_location)
        if shared_location is None:
            raise GeocodingError(NOT_FOUND_MESSAGE, 400)
        return shared_location

    parts = [part.strip() for part in address.split(",") if part.strip()]
    found = None
    broad_parts = {_normalize(city), _normalize(state), "india"}
    for index in range(min(len(parts), 3)):
        remaining = parts[index:]
        if all(_normalize(part) in broad_parts for part in remaining):
            break
        query = ", ".join([", ".join(remaining), city, state])
        found = _coordinates(_request(url, query), city, state)
        if found is not None:
            found = geocoding_store.location(
                found,
                geocoding_store.precision_of(found) if index == 0 else "APPROXIMATE",
            )
            break

    if found is None:
        tried = {_normalize(", ".join(parts[index:])) for index in range(min(len(parts), 3))}
        for partial in partial_addresses(address, city, state):
            if _normalize(partial) in tried:
                continue
            results = _request(url, ", ".join([partial, city, state]))
            matching = [
                item
                for item in results
                if isinstance(item, dict)
                and _normalize(partial) in _normalize(item.get("display_name") or "")
            ]
            found = _coordinates(matching, city, state)
            if found is not None:
                found = geocoding_store.location(found, "APPROXIMATE")
                break

    _remember(key, found)
    geocoding_store.write_cache(key, found, CACHE_SECONDS)
    if found is None:
        raise GeocodingError(NOT_FOUND_MESSAGE, 400)
    return found


def _remember(key: tuple[str, str], found) -> None:
    _cache[key] = (time.monotonic(), found)
    _cache.move_to_end(key)
    while len(_cache) > CACHE_LIMIT:
        _cache.popitem(last=False)


def geocode_city(city: str, state: str) -> tuple[Decimal, Decimal] | None:
    """Find a city center for databases that still require delivery coordinates."""
    from .google_maps import google_city, google_maps_enabled

    if google_maps_enabled():
        return google_city(city, state)
    url = str(current_app.config.get("GEOCODING_URL") or "").strip()
    if not url:
        return None
    key = (url, _normalize(f"\ncity\n{city}\n{state}"))
    cached = _cache.get(key)
    if cached is not None and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]
    found = None
    for item in _request(url, ", ".join([city, state])):
        if not isinstance(item, dict) or not isinstance(item.get("address"), dict):
            continue
        address = item["address"]
        names = {_normalize(value) for value in address.values() if isinstance(value, str)}
        names.add(_normalize(item.get("name") or ""))
        returned_state = address.get("state")
        if _normalize(city) not in names:
            continue
        if returned_state and _normalize(returned_state) != _normalize(state):
            continue
        try:
            latitude = Decimal(str(item["lat"]))
            longitude = Decimal(str(item["lon"]))
        except (KeyError, InvalidOperation, ValueError):
            continue
        if (
            latitude.is_finite()
            and longitude.is_finite()
            and -90 <= latitude <= 90
            and -180 <= longitude <= 180
        ):
            found = latitude, longitude
            break
    _cache[key] = (time.monotonic(), found)
    _cache.move_to_end(key)
    while len(_cache) > CACHE_LIMIT:
        _cache.popitem(last=False)
    return found
