"""Share OpenStreetMap cache entries and request limits across backend processes."""

import hashlib
import json
import time
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from flask import current_app
from sqlalchemy import delete, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from .extensions import db
from .models import GeocodingCache, GeocodingRateLimit
from .time_utils import utc_now

MAX_WAIT_SECONDS = 15


class Location(tuple):
    """Coordinates that retain whether the lookup identified the full address."""

    precision: str

    def __new__(cls, latitude: Decimal, longitude: Decimal, precision: str = "EXACT"):
        instance = super().__new__(cls, (latitude, longitude))
        instance.precision = precision
        return instance


def location(point: tuple[Decimal, Decimal], precision: str = "EXACT") -> Location:
    return Location(point[0], point[1], precision)


def precision_of(point) -> str:
    return getattr(point, "precision", "EXACT")


def _hash(*parts: str) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode("utf-8")).hexdigest()


def _now(session: Session):
    if session.get_bind().dialect.name == "mssql":
        return session.execute(text("SELECT SYSUTCDATETIME()")).scalar_one()
    return utc_now()


def read_cache(key: tuple[str, str]):
    """Return (found, location); found is true for cached unsuccessful lookups."""
    try:
        with Session(db.engine) as session:
            row = session.get(GeocodingCache, _hash(*key))
            if row is None or row.expires_at <= utc_now():
                return False, None
            if row.latitude is None or row.longitude is None:
                return True, None
            return True, Location(row.latitude, row.longitude, row.precision)
    except SQLAlchemyError as error:
        current_app.logger.warning("Shared address cache read failed (%s).", type(error).__name__)
        return False, None


def _rounded(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def write_cache(key: tuple[str, str], point, seconds: int) -> None:
    hashed = _hash(*key)
    try:
        with Session(db.engine) as session:
            row = session.get(GeocodingCache, hashed)
            if row is None:
                row = GeocodingCache(key=hashed)
                session.add(row)
            row.latitude = _rounded(point[0]) if point is not None else None
            row.longitude = _rounded(point[1]) if point is not None else None
            row.precision = precision_of(point) if point is not None else "NONE"
            row.expires_at = utc_now() + timedelta(seconds=seconds)
            session.commit()
    except SQLAlchemyError as error:
        current_app.logger.warning("Shared address cache write failed (%s).", type(error).__name__)


def wait_for_request(url: str) -> None:
    """Acquire a request slot shared by every process.

    One extra millisecond compensates for SQL Server rounding stored timestamps.
    """
    provider = _hash(url)
    deadline = time.monotonic() + MAX_WAIT_SECONDS
    while True:
        try:
            with Session(db.engine) as session:
                row = session.execute(
                    db.select(GeocodingRateLimit)
                    .where(GeocodingRateLimit.key == provider)
                    .with_hint(GeocodingRateLimit, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
                ).scalar_one_or_none()
                now = _now(session)
                if row is None:
                    session.add(
                        GeocodingRateLimit(
                            key=provider, next_request_at=now + timedelta(milliseconds=1001)
                        )
                    )
                    session.commit()
                    return
                if row.next_request_at <= now:
                    row.next_request_at = now + timedelta(milliseconds=1001)
                    session.commit()
                    return
                wait = (row.next_request_at - now).total_seconds()
        except IntegrityError:
            wait = 0.05
        if time.monotonic() >= deadline:
            raise TimeoutError("Address lookup queue is full.")
        time.sleep(min(max(wait, 0.01), 1.0))


def purge_geocoding_cache() -> int:
    result = db.session.execute(
        delete(GeocodingCache).where(GeocodingCache.expires_at <= utc_now())
    )
    db.session.commit()
    return result.rowcount or 0
