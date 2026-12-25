from datetime import UTC, datetime
from math import asin, cos, radians, sin, sqrt

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import true, update

from .auth import current_user_from_token
from .extensions import db
from .models import (
    CustomerOrder,
    DeliveryTrip,
    OrderStatusHistory,
    Payment,
    Restaurant,
    RiderProfile,
    TripOrder,
    User,
)

rider_blueprint = Blueprint("rider", __name__)
ACTIVE_ORDER_STATUSES = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY")
ACTIVE_TRIP_STATUSES = ("ASSIGNED", "IN_PROGRESS")


def _rider_user() -> User | None:
    user = current_user_from_token()
    return user if user is not None and user.role == "RIDER" else None


def _rider_profile(user: User) -> RiderProfile | None:
    return db.session.execute(
        db.select(RiderProfile).where(RiderProfile.user_id == user.id).with_for_update()
    ).scalar_one_or_none()


def _active_trip_for_rider(user_id: int) -> DeliveryTrip | None:
    return db.session.execute(
        db.select(DeliveryTrip)
        .where(
            DeliveryTrip.rider_user_id == user_id,
            DeliveryTrip.trip_status.in_(ACTIVE_TRIP_STATUSES),
        )
        .with_for_update()
    ).scalar_one_or_none()


def _distance_from_anchor(trip: DeliveryTrip, order: CustomerOrder) -> float:
    if trip.anchor_latitude is None or trip.anchor_longitude is None:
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


def _trip_orders(trip: DeliveryTrip) -> list[tuple[TripOrder, CustomerOrder]]:
    rows = db.session.execute(
        db.select(TripOrder, CustomerOrder)
        .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
        .where(TripOrder.trip_id == trip.id)
    ).all()
    return sorted(
        rows,
        key=lambda row: (_distance_from_anchor(trip, row[1]), row[0].drop_sequence),
    )


def _trip_payload(trip: DeliveryTrip, rows: list[tuple[TripOrder, CustomerOrder]]) -> dict:
    return {
        "id": trip.id,
        "restaurantId": trip.restaurant_id,
        "restaurant": db.session.get(Restaurant, trip.restaurant_id).name,
        "deliveryType": trip.delivery_type,
        "status": trip.trip_status,
        "orders": [
            {
                "id": order.id,
                "orderNumber": order.order_number,
                "status": order.order_status,
                "deliveryAddress": order.delivery_address_snapshot,
                "deliveryCity": order.delivery_city_snapshot,
                "latitude": f"{order.delivery_latitude:.6f}",
                "longitude": f"{order.delivery_longitude:.6f}",
                "grandTotal": f"{order.grand_total:.2f}",
                "dropSequence": position,
            }
            for position, (_, order) in enumerate(rows, start=1)
        ],
    }


@rider_blueprint.get("/rider/availability")
@jwt_required()
def get_rider_availability():
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    profile = db.session.get(RiderProfile, user.id)
    if profile is None:
        return jsonify(error="Rider profile not found."), 404
    return jsonify(available=profile.is_available)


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
    active_trip = _active_trip_for_rider(user.id)
    if available and active_trip is not None:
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
    profile = db.session.get(RiderProfile, user.id)
    if profile is None or not profile.is_available or _active_trip_for_rider(user.id):
        return jsonify(trips=[])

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
            )
            .order_by(DeliveryTrip.closed_at, DeliveryTrip.id)
        )
        .scalars()
        .all()
    )
    return jsonify(trips=[_trip_payload(trip, _trip_orders(trip)) for trip in trips])


@rider_blueprint.get("/trips/current")
@jwt_required()
def get_current_rider_trip():
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    trip = db.session.execute(
        db.select(DeliveryTrip).where(
            DeliveryTrip.rider_user_id == user.id,
            DeliveryTrip.trip_status.in_(ACTIVE_TRIP_STATUSES),
        )
    ).scalar_one_or_none()
    return jsonify(trip=_trip_payload(trip, _trip_orders(trip))) if trip else jsonify(trip=None)


@rider_blueprint.post("/trips/<int:trip_id>/accept")
@jwt_required()
def accept_rider_trip(trip_id: int):
    user = _rider_user()
    if user is None:
        return jsonify(error="Approved rider access is required."), 403
    profile = _rider_profile(user)
    if profile is None:
        return jsonify(error="Rider profile not found."), 404
    if not profile.is_available:
        return jsonify(error="Go available before accepting a delivery."), 409
    if _active_trip_for_rider(user.id) is not None:
        return jsonify(error="Finish your current trip before accepting another."), 409

    trip = db.session.execute(
        db.select(DeliveryTrip)
        .where(DeliveryTrip.id == trip_id)
        .with_for_update()
        .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if trip is None:
        return jsonify(error="Trip not found."), 404
    if trip.trip_status != "CLOSED" or trip.rider_user_id is not None:
        return jsonify(error="This trip has already been accepted or is no longer available."), 409

    trip.rider_user_id = user.id
    trip.trip_status = "ASSIGNED"
    profile.is_available = False
    db.session.commit()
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
    return jsonify(trip=_trip_payload(trip, _trip_orders(trip)))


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
    if not active_orders or any(order.order_status != "PREPARING" for order in active_orders):
        return jsonify(error="All active orders must be preparing before pickup."), 409
    now = datetime.now(UTC).replace(tzinfo=None)
    for order in active_orders:
        order.order_status = "OUT_FOR_DELIVERY"
        db.session.add(
            OrderStatusHistory(
                order_id=order.id,
                changed_by_user_id=user.id,
                from_status="PREPARING",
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

    payment = db.session.execute(
        db.select(Payment).where(Payment.order_id == order_id).with_for_update()
    ).scalar_one_or_none()
    if payment is None or payment.payment_method != "COD" or payment.payment_status != "PENDING":
        return jsonify(error="This order does not have a pending payment to collect."), 409

    now = datetime.now(UTC).replace(tzinfo=None)
    next_drop.order_status = "DELIVERED"
    payment.payment_status = "PAID"
    payment.paid_at = now
    db.session.add(
        OrderStatusHistory(
            order_id=next_drop.id,
            changed_by_user_id=user.id,
            from_status="OUT_FOR_DELIVERY",
            to_status="DELIVERED",
            changed_at=now,
            note="Rider completed the delivery and collected payment.",
        )
    )
    if all(order.order_status in {"DELIVERED", "CANCELLED"} for _, order in rows):
        trip.trip_status = "COMPLETED"
    db.session.commit()
    return jsonify(
        order={"id": next_drop.id, "status": next_drop.order_status},
        trip={"id": trip.id, "status": trip.trip_status},
    )
