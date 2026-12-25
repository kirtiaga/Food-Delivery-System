from datetime import datetime
from typing import Any

from flask import Blueprint, jsonify
from sqlalchemy import func

from .authorization import customer_required
from .extensions import db
from .models import (
    CustomerOrder,
    DeliveryTrip,
    OrderItem,
    OrderStatusHistory,
    Payment,
    Restaurant,
    TripOrder,
    User,
)
from .order_support import _error
from .time_utils import utc_now

customer_orders_blueprint = Blueprint("customer_orders", __name__)


def _iso_utc(value: datetime | None) -> str | None:
    return value.isoformat() + "Z" if value is not None else None


def _order_payload(
    order: CustomerOrder,
    restaurant_name: str,
    items: list[OrderItem],
    history: list[OrderStatusHistory],
    payment: Payment | None,
    trip: DeliveryTrip | None,
    trip_order_count: int,
) -> dict[str, Any]:
    now = utc_now()
    trip_is_open = trip is not None and trip.trip_status == "OPEN" and trip.closes_at > now
    cancellation_allowed = order.order_status == "PLACED" and (
        order.delivery_type == "EXPRESS" or trip_is_open
    )
    trip_status = (
        "CLOSED"
        if trip is not None and trip.trip_status == "OPEN" and trip.closes_at <= now
        else trip.trip_status if trip is not None else None
    )

    return {
        "id": order.id,
        "orderNumber": order.order_number,
        "status": order.order_status,
        "restaurant": restaurant_name,
        "deliveryType": order.delivery_type,
        "placedAt": _iso_utc(order.placed_at),
        "deliveryAddress": order.delivery_address_snapshot,
        "deliveryCity": order.delivery_city_snapshot,
        "subtotal": f"{order.subtotal_amount:.2f}",
        "deliveryFee": f"{order.delivery_fee:.2f}",
        "grandTotal": f"{order.grand_total:.2f}",
        "paymentMethod": payment.payment_method if payment else None,
        "paymentStatus": payment.payment_status if payment else None,
        "cancellationAllowed": cancellation_allowed,
        "items": [
            {
                "name": item.item_name_snapshot,
                "quantity": item.quantity,
                "unitPrice": f"{item.unit_price_snapshot:.2f}",
                "lineTotal": f"{item.line_total:.2f}",
            }
            for item in items
        ],
        "history": [
            {
                "fromStatus": entry.from_status,
                "status": entry.to_status,
                "changedAt": _iso_utc(entry.changed_at),
                "note": entry.note,
            }
            for entry in history
        ],
        "trip": (
            {
                "id": trip.id,
                "status": trip_status,
                "deliveryType": trip.delivery_type,
                "openedAt": _iso_utc(trip.opened_at),
                "closesAt": _iso_utc(trip.closes_at),
                "orderCount": trip_order_count,
            }
            if trip is not None
            else None
        ),
    }


def _customer_order_payloads(customer_id: int, order_id: int | None = None) -> list[dict[str, Any]]:
    query = (
        db.select(CustomerOrder, Restaurant.name)
        .join(Restaurant, Restaurant.id == CustomerOrder.restaurant_id)
        .where(CustomerOrder.customer_user_id == customer_id)
        .order_by(CustomerOrder.placed_at.desc(), CustomerOrder.id.desc())
    )
    if order_id is not None:
        query = query.where(CustomerOrder.id == order_id)
    order_rows = db.session.execute(query).all()
    if not order_rows:
        return []

    order_ids = [order.id for order, _ in order_rows]
    item_rows = (
        db.session.execute(
            db.select(OrderItem).where(OrderItem.order_id.in_(order_ids)).order_by(OrderItem.id)
        )
        .scalars()
        .all()
    )
    history_rows = (
        db.session.execute(
            db.select(OrderStatusHistory)
            .where(OrderStatusHistory.order_id.in_(order_ids))
            .order_by(OrderStatusHistory.changed_at, OrderStatusHistory.id)
        )
        .scalars()
        .all()
    )
    payment_rows = (
        db.session.execute(db.select(Payment).where(Payment.order_id.in_(order_ids)))
        .scalars()
        .all()
    )
    trip_rows = db.session.execute(
        db.select(TripOrder, DeliveryTrip)
        .join(DeliveryTrip, DeliveryTrip.id == TripOrder.trip_id)
        .where(TripOrder.order_id.in_(order_ids))
    ).all()

    items_by_order: dict[int, list[OrderItem]] = {}
    histories_by_order: dict[int, list[OrderStatusHistory]] = {}
    payments_by_order: dict[int, Payment] = {}
    trips_by_order: dict[int, DeliveryTrip] = {}
    trip_order_counts: dict[int, int] = {}
    trip_ids: set[int] = set()
    for item in item_rows:
        items_by_order.setdefault(item.order_id, []).append(item)
    for entry in history_rows:
        histories_by_order.setdefault(entry.order_id, []).append(entry)
    for payment in payment_rows:
        payments_by_order[payment.order_id] = payment
    for membership, trip in trip_rows:
        trips_by_order[membership.order_id] = trip
        trip_ids.add(trip.id)
    if trip_ids:
        for trip_id, count in db.session.execute(
            db.select(TripOrder.trip_id, func.count())
            .where(TripOrder.trip_id.in_(trip_ids))
            .group_by(TripOrder.trip_id)
        ):
            trip_order_counts[trip_id] = count

    return [
        _order_payload(
            order,
            restaurant_name,
            items_by_order.get(order.id, []),
            histories_by_order.get(order.id, []),
            payments_by_order.get(order.id),
            trips_by_order.get(order.id),
            (
                trip_order_counts.get(trips_by_order[order.id].id, 0)
                if order.id in trips_by_order
                else 0
            ),
        )
        for order, restaurant_name in order_rows
    ]


@customer_orders_blueprint.get("")
@customer_required
def list_customer_orders(customer: User):
    return jsonify(orders=_customer_order_payloads(customer.id))


@customer_orders_blueprint.get("/<int:order_id>")
@customer_required
def get_customer_order(customer: User, order_id: int):
    orders = _customer_order_payloads(customer.id, order_id)
    if not orders:
        return _error("Order not found.", 404)
    return jsonify(order=orders[0])


@customer_orders_blueprint.post("/<int:order_id>/cancel")
@customer_required
def cancel_customer_order(customer: User, order_id: int):
    order = db.session.execute(
        db.select(CustomerOrder)
        .where(CustomerOrder.id == order_id, CustomerOrder.customer_user_id == customer.id)
        .with_for_update()
        .with_hint(CustomerOrder, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if order is None:
        return _error("Order not found.", 404)
    if order.order_status != "PLACED":
        return _error("Only placed orders can be cancelled.", 409)

    trip_order = db.session.execute(
        db.select(TripOrder).where(TripOrder.order_id == order.id)
    ).scalar_one_or_none()
    trip = (
        db.session.execute(
            db.select(DeliveryTrip)
            .where(DeliveryTrip.id == trip_order.trip_id)
            .with_for_update()
            .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        ).scalar_one_or_none()
        if trip_order is not None
        else None
    )
    now = utc_now()
    if order.delivery_type == "SAVER" and (
        trip is None or trip.trip_status != "OPEN" or trip.closes_at <= now
    ):
        return _error("Saver orders can only be cancelled while their trip is open.", 409)

    payment = db.session.execute(
        db.select(Payment).where(Payment.order_id == order.id).with_for_update()
    ).scalar_one_or_none()
    if payment is not None and payment.payment_status == "PENDING":
        payment.payment_status = "CANCELLED"
    order.order_status = "CANCELLED"
    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            changed_by_user_id=customer.id,
            from_status="PLACED",
            to_status="CANCELLED",
            changed_at=now,
            note="Customer cancelled the order.",
        )
    )
    if trip is not None and trip.trip_status == "OPEN":
        active_count = db.session.execute(
            db.select(func.count())
            .select_from(TripOrder)
            .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
            .where(
                TripOrder.trip_id == trip.id,
                CustomerOrder.order_status != "CANCELLED",
            )
        ).scalar_one()
        if active_count == 0:
            trip.trip_status = "CLOSED"
            trip.closed_at = now
    db.session.commit()
    return jsonify(order={"id": order.id, "status": order.order_status})
