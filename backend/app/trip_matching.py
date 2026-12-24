import math
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func

from .extensions import db
from .models import CustomerOrder, DeliveryTrip, TripOrder
from .time_utils import utc_now

EARTH_RADIUS_METERS = 6_371_000
SAVER_RADIUS_METERS = 300
SAVER_BATCH_LIMIT = 4
SAVER_BATCH_WINDOW = timedelta(minutes=10)


def _distance_meters(
    latitude_a: Decimal,
    longitude_a: Decimal,
    latitude_b: Decimal,
    longitude_b: Decimal,
) -> float:
    lat_a = math.radians(float(latitude_a))
    lat_b = math.radians(float(latitude_b))
    delta_lat = lat_b - lat_a
    delta_lon = math.radians(float(longitude_b - longitude_a))
    haversine = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat_a) * math.cos(lat_b) * math.sin(delta_lon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_METERS * math.asin(math.sqrt(min(1.0, haversine)))


def close_expired_saver_trips(now: datetime | None = None) -> int:
    current_time = now or utc_now()
    trips = (
        db.session.execute(
            db.select(DeliveryTrip)
            .where(
                DeliveryTrip.delivery_type == "SAVER",
                DeliveryTrip.trip_status == "OPEN",
                DeliveryTrip.closes_at <= current_time,
            )
            .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        )
        .scalars()
        .all()
    )
    for trip in trips:
        trip.trip_status = "CLOSED"
        trip.closed_at = trip.closes_at
    if trips:
        db.session.flush()
    return len(trips)


def _open_trip(*, order: CustomerOrder, now: datetime, status: str) -> DeliveryTrip:
    is_open_saver = order.delivery_type == "SAVER" and status == "OPEN"
    trip = DeliveryTrip(
        restaurant_id=order.restaurant_id,
        delivery_type=order.delivery_type,
        trip_status=status,
        anchor_latitude=order.delivery_latitude,
        anchor_longitude=order.delivery_longitude,
        opened_at=now,
        closes_at=now + SAVER_BATCH_WINDOW if is_open_saver else now,
        closed_at=None if is_open_saver else now,
    )
    db.session.add(trip)
    db.session.flush()
    return trip


def _add_to_trip(
    trip: DeliveryTrip,
    order: CustomerOrder,
    *,
    drop_sequence: int,
    now: datetime,
    close_when_full: bool = False,
) -> DeliveryTrip:
    db.session.add(
        TripOrder(
            trip_id=trip.id,
            order_id=order.id,
            restaurant_id=order.restaurant_id,
            delivery_type=order.delivery_type,
            drop_sequence=drop_sequence,
        )
    )
    if trip.delivery_type == "SAVER" and close_when_full:
        trip.trip_status = "CLOSED"
        trip.closed_at = now
    db.session.flush()
    return trip


def trip_for_order(*, order: CustomerOrder, now: datetime) -> DeliveryTrip:
    close_expired_saver_trips(now)
    if order.delivery_type == "EXPRESS":
        trip = _open_trip(order=order, now=now, status="CLOSED")
        return _add_to_trip(trip, order, drop_sequence=1, now=now)

    candidates = (
        db.session.execute(
            db.select(DeliveryTrip)
            .where(
                DeliveryTrip.restaurant_id == order.restaurant_id,
                DeliveryTrip.delivery_type == "SAVER",
                DeliveryTrip.trip_status == "OPEN",
                DeliveryTrip.closes_at > now,
            )
            .order_by(DeliveryTrip.opened_at, DeliveryTrip.id)
            .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        )
        .scalars()
        .all()
    )
    for trip in candidates:
        active_member_count = db.session.execute(
            db.select(func.count())
            .select_from(TripOrder)
            .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
            .where(
                TripOrder.trip_id == trip.id,
                CustomerOrder.order_status != "CANCELLED",
            )
        ).scalar_one()
        if active_member_count >= SAVER_BATCH_LIMIT:
            continue
        highest_sequence = db.session.execute(
            db.select(func.max(TripOrder.drop_sequence)).where(TripOrder.trip_id == trip.id)
        ).scalar_one()
        available_sequence = (highest_sequence or 0) + 1
        if trip.anchor_latitude is None or trip.anchor_longitude is None:
            continue
        distance = _distance_meters(
            trip.anchor_latitude,
            trip.anchor_longitude,
            order.delivery_latitude,
            order.delivery_longitude,
        )
        if distance <= SAVER_RADIUS_METERS:
            return _add_to_trip(
                trip,
                order,
                drop_sequence=available_sequence,
                now=now,
                close_when_full=active_member_count + 1 >= SAVER_BATCH_LIMIT,
            )

    trip = _open_trip(order=order, now=now, status="OPEN")
    return _add_to_trip(trip, order, drop_sequence=1, now=now)
