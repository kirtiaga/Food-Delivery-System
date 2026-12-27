from collections.abc import Iterable
from datetime import UTC, datetime
from math import asin, cos, radians, sin, sqrt

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, true, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased

from .auth import current_user_from_token
from .extensions import db
from .models import (
    City,
    CustomerOrder,
    DeliveryTrip,
    OrderStatusHistory,
    Payment,
    Restaurant,
    RiderProfile,
    TripOrder,
    User,
)
from .order_support import order_location_precision
from .payments import lock_payment, trip_has_unpaid_online_orders, unpaid_online_orders
from .trip_matching import ACTIVE_ORDER_STATUSES, release_trip_without_remaining_orders

rider_blueprint = Blueprint("rider", __name__)
ACTIVE_TRIP_STATUSES = ("ASSIGNED", "IN_PROGRESS")


def _rider_user() -> User | None:
    user = current_user_from_token()
    return user if user is not None and user.role == "RIDER" else None


def _rider_profile(user: User) -> RiderProfile | None:
    return db.session.execute(
        db.select(RiderProfile)
        .where(RiderProfile.user_id == user.id)
        .with_for_update()
        .with_hint(RiderProfile, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


def _release_finished_trips_and_get_active(user_id: int) -> tuple[DeliveryTrip | None, bool]:
    trips = (
        db.session.execute(
            db.select(DeliveryTrip)
            .where(
                DeliveryTrip.rider_user_id == user_id,
                DeliveryTrip.trip_status.in_(ACTIVE_TRIP_STATUSES),
            )
            .order_by(DeliveryTrip.id)
            .with_for_update()
            .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
            .execution_options(populate_existing=True)
        )
        .scalars()
        .all()
    )
    now = datetime.now(UTC).replace(tzinfo=None)
    remaining = []
    released = False
    for trip in trips:
        if release_trip_without_remaining_orders(trip, now):
            released = True
        else:
            remaining.append(trip)
    return (remaining[0] if remaining else None), released


def _distance_from_anchor(trip: DeliveryTrip, order: CustomerOrder) -> float:
    if (
        trip.anchor_latitude is None
        or trip.anchor_longitude is None
        or order.delivery_latitude is None
        or order.delivery_longitude is None
    ):
        return float(order.id)
    latitude_one = radians(float(trip.anchor_latitude))
    latitude_two = radians(float(order.delivery_latitude))
    latitude_delta = latitude_two - latitude_one
    longitude_delta = radians(float(order.delivery_longitude) - float(trip.anchor_longitude))
    haversine = (
        sin(latitude_delta / 2) ** 2
        + cos(latitude_one) * cos(latitude_two) * sin(longitude_delta / 2) ** 2
    )
    return 6_371_000 * 2 * asin(sqrt(haversine))


def _sort_by_route(
    trip: DeliveryTrip, rows: Iterable[tuple[TripOrder, CustomerOrder]]
) -> list[tuple[TripOrder, CustomerOrder]]:
    return sorted(
        rows,
        key=lambda row: (_distance_from_anchor(trip, row[1]), row[0].drop_sequence),
    )


def _trip_orders(trip: DeliveryTrip) -> list[tuple[TripOrder, CustomerOrder]]:
    rows = db.session.execute(
        db.select(TripOrder, CustomerOrder)
        .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
        .where(TripOrder.trip_id == trip.id)
    ).all()
    return _sort_by_route(trip, rows)


def _trip_payload(
    trip: DeliveryTrip,
    rows: list[tuple[TripOrder, CustomerOrder]],
    restaurant: Restaurant,
    city_name: str,
    payments: dict[int, Payment],
) -> dict:
    return {
        "id": trip.id,
        "restaurantId": trip.restaurant_id,
        "restaurant": restaurant.name,
        "restaurantAddress": restaurant.address_text,
        "restaurantCity": city_name,
        "deliveryType": trip.delivery_type,
        "status": trip.trip_status,
        "orders": [
            {
                "id": order.id,
                "orderNumber": order.order_number,
                "status": order.order_status,
                "deliveryAddress": order.delivery_address_snapshot,
                "deliveryCity": order.delivery_city_snapshot,
                "locationPrecision": order_location_precision(order),
                "latitude": (
                    f"{order.delivery_latitude:.6f}"
                    if order.delivery_latitude is not None
                    else None
                ),
                "longitude": (
                    f"{order.delivery_longitude:.6f}"
                    if order.delivery_longitude is not None
                    else None
                ),
                "grandTotal": f"{order.grand_total:.2f}",
                "paymentMethod": (
                    payments[order.id].payment_method if order.id in payments else None
                ),
                "paymentStatus": (
                    payments[order.id].payment_status if order.id in payments else None
                ),
                "dropSequence": position,
            }
            for position, (_, order) in enumerate(rows, start=1)
        ],
    }


def _trip_payloads(trips: list[DeliveryTrip]) -> list[dict]:
    if not trips:
        return []
    # Stay below SQL Server's limit on parameters per statement.
    chunk_size = 1000
    restaurant_ids = list({trip.restaurant_id for trip in trips})
    restaurants: dict[int, tuple[Restaurant, str]] = {}
    for start in range(0, len(restaurant_ids), chunk_size):
        for restaurant, city_name in db.session.execute(
            db.select(Restaurant, City.name)
            .join(City, City.id == Restaurant.city_id)
            .where(Restaurant.id.in_(restaurant_ids[start : start + chunk_size]))
        ):
            restaurants[restaurant.id] = (restaurant, city_name)

    rows_by_trip: dict[int, list[tuple[TripOrder, CustomerOrder]]] = {trip.id: [] for trip in trips}
    trip_ids = list(rows_by_trip)
    for start in range(0, len(trip_ids), chunk_size):
        for membership, order in db.session.execute(
            db.select(TripOrder, CustomerOrder)
            .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
            .where(TripOrder.trip_id.in_(trip_ids[start : start + chunk_size]))
        ):
            rows_by_trip[membership.trip_id].append((membership, order))

    payments: dict[int, Payment] = {}
    order_ids = [order.id for rows in rows_by_trip.values() for _, order in rows]
    for start in range(0, len(order_ids), chunk_size):
        for payment in db.session.execute(
            db.select(Payment).where(Payment.order_id.in_(order_ids[start : start + chunk_size]))
        ).scalars():
            payments[payment.order_id] = payment

    payloads = []
    for trip in trips:
        rows = _sort_by_route(trip, rows_by_trip[trip.id])
        restaurant, city_name = restaurants[trip.restaurant_id]
        payloads.append(_trip_payload(trip, rows, restaurant, city_name, payments))
    return payloads


@rider_blueprint.get("/rider/availability")
@jwt_required()
def get_rider_availability():
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    profile = _rider_profile(user)
    if profile is None:
        return jsonify(error="Rider profile not found."), 404
    _, released = _release_finished_trips_and_get_active(user.id)
    available = profile.is_available
    if released:
        db.session.commit()
    return jsonify(available=available)


@rider_blueprint.put("/rider/availability")
@jwt_required()
def update_rider_availability():
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    payload = request.get_json(silent=True)
    available = payload.get("available") if isinstance(payload, dict) else None
    if not isinstance(available, bool):
        return jsonify(error="Choose whether you are available for deliveries."), 400

    profile = _rider_profile(user)
    if profile is None:
        return jsonify(error="Rider profile not found."), 404
    active_trip, _ = _release_finished_trips_and_get_active(user.id)
    if available and active_trip is not None:
        # Any released legacy trips can be persisted together with this response.
        db.session.commit()
        return jsonify(error="Finish your current trip before going available."), 409

    profile.is_available = available
    db.session.commit()
    return jsonify(available=profile.is_available)


@rider_blueprint.get("/trips/available")
@jwt_required()
def list_available_trips():
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    now = datetime.now(UTC).replace(tzinfo=None)
    db.session.execute(
        update(DeliveryTrip)
        .where(DeliveryTrip.trip_status == "OPEN", DeliveryTrip.closes_at <= now)
        .values(trip_status="CLOSED", closed_at=now)
        .execution_options(synchronize_session=False)
    )
    db.session.commit()
    profile = _rider_profile(user)
    if profile is None:
        return jsonify(trips=[])
    active_trip, released = _release_finished_trips_and_get_active(user.id)
    is_available = profile.is_available
    if released:
        db.session.commit()
    if not is_available or active_trip is not None:
        return jsonify(trips=[])

    unprepared_membership = aliased(TripOrder)
    unprepared_order = aliased(CustomerOrder)
    trips = (
        db.session.execute(
            db.select(DeliveryTrip)
            .join(Restaurant, Restaurant.id == DeliveryTrip.restaurant_id)
            .where(
                DeliveryTrip.trip_status == "CLOSED",
                DeliveryTrip.rider_user_id.is_(None),
                Restaurant.is_active == true(),
                db.select(TripOrder.order_id)
                .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
                .where(
                    TripOrder.trip_id == DeliveryTrip.id,
                    CustomerOrder.order_status.in_(ACTIVE_ORDER_STATUSES),
                )
                .exists(),
                ~db.select(unprepared_membership.order_id)
                .join(unprepared_order, unprepared_order.id == unprepared_membership.order_id)
                .where(
                    unprepared_membership.trip_id == DeliveryTrip.id,
                    unprepared_order.order_status.not_in(("PREPARED", "CANCELLED")),
                )
                .exists(),
            )
            .order_by(DeliveryTrip.closed_at, DeliveryTrip.id)
        )
        .scalars()
        .all()
    )
    return jsonify(trips=_trip_payloads(list(trips)))


@rider_blueprint.get("/trips/current")
@jwt_required()
def get_current_rider_trip():
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    _rider_profile(user)
    trip, released = _release_finished_trips_and_get_active(user.id)
    payload = _trip_payloads([trip])[0] if trip is not None else None
    if released:
        db.session.commit()
    return jsonify(trip=payload)


@rider_blueprint.get("/rider/trips/history")
@jwt_required()
def get_rider_trip_history():
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    trips = (
        db.session.execute(
            db.select(DeliveryTrip)
            .where(
                DeliveryTrip.rider_user_id == user.id,
                DeliveryTrip.trip_status == "COMPLETED",
            )
            .order_by(
                func.coalesce(
                    DeliveryTrip.completed_at,
                    DeliveryTrip.closed_at,
                    DeliveryTrip.opened_at,
                ).desc(),
                DeliveryTrip.id.desc(),
            )
            .limit(50)
        )
        .scalars()
        .all()
    )
    return jsonify(trips=_trip_payloads(list(trips)))


@rider_blueprint.post("/trips/<int:trip_id>/accept")
@jwt_required()
def accept_rider_trip(trip_id: int):
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    profile = _rider_profile(user)
    if profile is None:
        return jsonify(error="Rider profile not found."), 404
    active_trip, released = _release_finished_trips_and_get_active(user.id)

    def conflict(message: str, status: int = 409):
        if released:
            db.session.commit()
        else:
            db.session.rollback()
        return jsonify(error=message), status

    if not profile.is_available:
        return conflict("Go available before accepting a delivery.")
    if active_trip is not None:
        return conflict("Finish your current trip before accepting another.")

    trip = db.session.execute(
        db.select(DeliveryTrip)
        .where(DeliveryTrip.id == trip_id)
        .with_for_update()
        .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if trip is None:
        return conflict("Trip not found.", 404)
    if trip.trip_status == "CANCELLED":
        return conflict("This trip has no active orders.")
    if trip.trip_status != "CLOSED" or trip.rider_user_id is not None:
        return conflict("This trip has already been accepted or is no longer available.")

    active_order = db.session.execute(
        db.select(TripOrder.order_id)
        .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
        .where(
            TripOrder.trip_id == trip.id,
            CustomerOrder.order_status.in_(ACTIVE_ORDER_STATUSES),
        )
        .limit(1)
    ).first()
    if active_order is None:
        return conflict("This trip has no active orders.")
    unprepared_order = db.session.execute(
        db.select(CustomerOrder.id)
        .join(TripOrder, TripOrder.order_id == CustomerOrder.id)
        .where(
            TripOrder.trip_id == trip.id,
            CustomerOrder.order_status.not_in(("PREPARED", "CANCELLED")),
        )
        .limit(1)
    ).first()
    if unprepared_order is not None:
        return conflict(
            "The restaurant must prepare all active orders before a rider can accept this trip."
        )
    if trip_has_unpaid_online_orders(trip.id):
        return conflict("This trip contains an unpaid online order.")

    if released:
        # Release previous trips before assigning another under the unique rider index.
        db.session.flush()
    trip.rider_user_id = user.id
    trip.trip_status = "ASSIGNED"
    trip.assigned_at = datetime.now(UTC).replace(tzinfo=None)
    profile.is_available = False
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="This trip could not be accepted. Refresh and try again."), 409
    return jsonify(trip={"id": trip.id, "status": trip.trip_status})


@rider_blueprint.get("/trips/<int:trip_id>")
@jwt_required()
def get_rider_trip(trip_id: int):
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    trip = db.session.get(DeliveryTrip, trip_id)
    if trip is None:
        return jsonify(error="Trip not found."), 404
    if trip.rider_user_id != user.id:
        return jsonify(error="This trip belongs to another rider."), 403
    return jsonify(trip=_trip_payloads([trip])[0])


@rider_blueprint.post("/trips/<int:trip_id>/pickup")
@jwt_required()
def pickup_rider_trip(trip_id: int):
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    trip = db.session.execute(
        db.select(DeliveryTrip)
        .where(DeliveryTrip.id == trip_id, DeliveryTrip.rider_user_id == user.id)
        .with_for_update()
        .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if trip is None:
        return jsonify(error="Trip not found."), 404
    if trip.trip_status != "ASSIGNED":
        return jsonify(error="This trip is not ready for pickup."), 409

    rows = _trip_orders(trip)
    active_orders = [order for _, order in rows if order.order_status in ACTIVE_ORDER_STATUSES]
    if not active_orders or any(order.order_status != "PREPARED" for order in active_orders):
        return jsonify(error="All active orders must be prepared before pickup."), 409
    if unpaid_online_orders([order.id for order in active_orders]):
        db.session.rollback()
        return jsonify(error="This trip contains an unpaid online order."), 409
    now = datetime.now(UTC).replace(tzinfo=None)
    for order in active_orders:
        order.order_status = "OUT_FOR_DELIVERY"
        db.session.add(
            OrderStatusHistory(
                order_id=order.id,
                changed_by_user_id=user.id,
                from_status="PREPARED",
                to_status="OUT_FOR_DELIVERY",
                changed_at=now,
                note="Rider picked up the trip.",
            )
        )
    trip.trip_status = "IN_PROGRESS"
    db.session.commit()
    return jsonify(trip={"id": trip.id, "status": trip.trip_status})


@rider_blueprint.post("/trips/<int:trip_id>/deliver")
@jwt_required()
def deliver_rider_order(trip_id: int):
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    payload = request.get_json(silent=True)
    order_id = payload.get("orderId") if isinstance(payload, dict) else None
    if isinstance(order_id, bool) or not isinstance(order_id, int) or order_id <= 0:
        return jsonify(error="Choose a valid delivery drop."), 400

    trip = db.session.execute(
        db.select(DeliveryTrip)
        .where(
            DeliveryTrip.id == trip_id,
            DeliveryTrip.rider_user_id == user.id,
            DeliveryTrip.trip_status == "IN_PROGRESS",
        )
        .with_for_update()
        .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if trip is None:
        return jsonify(error="Active trip not found."), 404
    rows = _trip_orders(trip)
    next_drop = next((order for _, order in rows if order.order_status == "OUT_FOR_DELIVERY"), None)
    if next_drop is None or next_drop.id != order_id:
        return jsonify(error="Deliver the next drop in the route first."), 409

    payment = lock_payment(order_id)
    collect_cash = (
        payment is not None
        and payment.payment_method == "COD"
        and payment.payment_status == "PENDING"
    )
    prepaid = (
        payment is not None
        and payment.payment_method == "ONLINE"
        and payment.payment_status == "PAID"
    )
    if not collect_cash and not prepaid:
        return jsonify(error="This order does not have a pending payment to collect."), 409

    now = datetime.now(UTC).replace(tzinfo=None)
    next_drop.order_status = "DELIVERED"
    if collect_cash:
        payment.payment_status = "PAID"
        payment.paid_at = now
    db.session.add(
        OrderStatusHistory(
            order_id=next_drop.id,
            changed_by_user_id=user.id,
            from_status="OUT_FOR_DELIVERY",
            to_status="DELIVERED",
            changed_at=now,
            note=(
                "Rider completed the delivery and collected payment."
                if collect_cash
                else "Rider completed the delivery of a prepaid order."
            ),
        )
    )
    if all(order.order_status in {"DELIVERED", "CANCELLED"} for _, order in rows):
        trip.trip_status = "COMPLETED"
        trip.completed_at = now
    db.session.commit()
    return jsonify(
        order={
            "id": next_drop.id,
            "status": next_drop.order_status,
            "paymentMethod": payment.payment_method,
        },
        trip={"id": trip.id, "status": trip.trip_status},
    )
