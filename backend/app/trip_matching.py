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


ACTIVE_ORDER_STATUSES = ("PLACED", "ACCEPTED", "PREPARING", "PREPARED", "OUT_FOR_DELIVERY")


def close_expired_saver_trips(
    now: datetime | None = None, *, restaurant_id: int | None = None
) -> int:
    current_time = now or utc_now()
    query = (
        db.select(DeliveryTrip)
        .where(
            DeliveryTrip.delivery_type == "SAVER",
            DeliveryTrip.trip_status == "OPEN",
            DeliveryTrip.closes_at <= current_time,
        )
        .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    )
    if restaurant_id is not None:
        query = query.where(DeliveryTrip.restaurant_id == restaurant_id)
    trips = db.session.execute(query).scalars().all()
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
    # SQL Server requires the Saver trip to remain open while adding its member.
    db.session.flush()
    if trip.delivery_type == "SAVER" and close_when_full:
        trip.trip_status = "CLOSED"
        trip.closed_at = now
        db.session.flush()
    return trip


def find_saver_trip(
    *,
    restaurant_id: int,
    latitude: Decimal | None,
    longitude: Decimal | None,
    now: datetime,
    lock: bool = True,
    precision: str | None = None,
) -> tuple[DeliveryTrip, int] | None:
    if latitude is None or longitude is None or precision in {"APPROXIMATE", "NONE"}:
        return None
    query = (
        db.select(DeliveryTrip)
        .where(
            DeliveryTrip.restaurant_id == restaurant_id,
            DeliveryTrip.delivery_type == "SAVER",
            DeliveryTrip.trip_status == "OPEN",
            DeliveryTrip.closes_at > now,
        )
        .order_by(DeliveryTrip.opened_at, DeliveryTrip.id)
    )
    if lock:
        query = query.with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    candidates = db.session.execute(query).scalars().all()
    if not candidates:
        return None

    counts = {
        trip_id: count
        for trip_id, count in db.session.execute(
            db.select(TripOrder.trip_id, func.count())
            .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
            .where(
                TripOrder.trip_id.in_([trip.id for trip in candidates]),
                CustomerOrder.order_status != "CANCELLED",
            )
            .group_by(TripOrder.trip_id)
        )
    }
    approximate_trips = set(
        db.session.execute(
            db.select(TripOrder.trip_id)
            .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
            .where(
                TripOrder.trip_id.in_([trip.id for trip in candidates]),
                CustomerOrder.delivery_location_precision.in_(("APPROXIMATE", "NONE")),
            )
        ).scalars()
    )
    for trip in candidates:
        if trip.id in approximate_trips:
            continue
        active_member_count = counts.get(trip.id, 0)
        if active_member_count >= SAVER_BATCH_LIMIT:
            continue
        if trip.anchor_latitude is None or trip.anchor_longitude is None:
            continue
        distance = _distance_meters(
            trip.anchor_latitude,
            trip.anchor_longitude,
            latitude,
            longitude,
        )
        if distance <= SAVER_RADIUS_METERS:
            return trip, active_member_count
    return None


def trip_for_order(*, order: CustomerOrder, now: datetime) -> DeliveryTrip:
    close_expired_saver_trips(now, restaurant_id=order.restaurant_id)
    if order.delivery_type == "EXPRESS":
        trip = _open_trip(order=order, now=now, status="CLOSED")
        return _add_to_trip(trip, order, drop_sequence=1, now=now)

    match = find_saver_trip(
        restaurant_id=order.restaurant_id,
        latitude=order.delivery_latitude,
        longitude=order.delivery_longitude,
        now=now,
        precision=order.delivery_location_precision,
    )
    if match is not None:
        trip, active_member_count = match
        highest_sequence = db.session.execute(
            db.select(func.max(TripOrder.drop_sequence)).where(TripOrder.trip_id == trip.id)
        ).scalar_one()
        return _add_to_trip(
            trip,
            order,
            drop_sequence=(highest_sequence or 0) + 1,
            now=now,
            close_when_full=active_member_count + 1 >= SAVER_BATCH_LIMIT,
        )

    trip = _open_trip(order=order, now=now, status="OPEN")
    return _add_to_trip(trip, order, drop_sequence=1, now=now)


def lock_trip_for_order(order_id: int) -> DeliveryTrip | None:
    trip_id = db.session.execute(
        db.select(TripOrder.trip_id).where(TripOrder.order_id == order_id)
    ).scalar_one_or_none()
    if trip_id is None:
        return None
    return db.session.execute(
        db.select(DeliveryTrip)
        .where(DeliveryTrip.id == trip_id)
        .with_for_update()
        .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


def release_trip_without_remaining_orders(trip: DeliveryTrip, now: datetime) -> bool:
    if trip.trip_status in {"COMPLETED", "CANCELLED"}:
        return False
    db.session.flush()
    statuses = (
        db.session.execute(
            db.select(CustomerOrder.order_status)
            .join(TripOrder, TripOrder.order_id == CustomerOrder.id)
            .where(TripOrder.trip_id == trip.id)
        )
        .scalars()
        .all()
    )
    if any(status in ACTIVE_ORDER_STATUSES for status in statuses):
        return False
    if "DELIVERED" in statuses:
        trip.trip_status = "COMPLETED"
        trip.completed_at = now
    else:
        trip.trip_status = "CANCELLED"
    if trip.closed_at is None:
        trip.closed_at = now
    return True
