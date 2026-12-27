from dataclasses import dataclass
from typing import Any

from flask import Blueprint, jsonify, request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from .authorization import customer_required
from .delivery_estimates import estimated_delivery
from .extensions import db
from .models import (
    MAX_COMMENT_LENGTH,
    MAX_RATING,
    MIN_RATING,
    CustomerOrder,
    CustomerReview,
    DeliveryTrip,
    OrderItem,
    OrderStatusHistory,
    Payment,
    Restaurant,
    TripOrder,
    User,
)
from .order_support import _error, order_location_precision
from .payment_expiry import payment_deadline
from .payments import PaymentProviderError, cancel_order_payment, lock_payment
from .time_utils import iso_utc, utc_now
from .trip_matching import lock_trip_for_order, release_trip_without_remaining_orders
from .validation import utf16_length

customer_orders_blueprint = Blueprint("customer_orders", __name__)
DEFAULT_ORDER_PAGE_SIZE = 20
MAX_ORDER_PAGE_SIZE = 100
MAX_ORDER_OFFSET = 2_147_483_647


@dataclass(frozen=True)
class _OrderDetails:
    order: CustomerOrder
    restaurant_name: str
    items: list[OrderItem]
    history: list[OrderStatusHistory]
    payment: Payment | None
    trip: DeliveryTrip | None
    trip_order_count: int
    review: CustomerReview | None


def _order_payload(details: _OrderDetails) -> dict[str, Any]:
    order = details.order
    restaurant_name = details.restaurant_name
    items = details.items
    history = details.history
    payment = details.payment
    trip = details.trip
    trip_order_count = details.trip_order_count
    review = details.review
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
        "placedAt": iso_utc(order.placed_at),
        "deliveryAddress": order.delivery_address_snapshot,
        "deliveryCity": order.delivery_city_snapshot,
        "locationPrecision": order_location_precision(order),
        "paymentExpiresAt": (
            iso_utc(payment_deadline(order))
            if payment is not None
            and payment.payment_method == "ONLINE"
            and payment.payment_status == "PENDING"
            and order.order_status == "PLACED"
            else None
        ),
        "subtotal": f"{order.subtotal_amount:.2f}",
        "deliveryFee": f"{order.delivery_fee:.2f}",
        "grandTotal": f"{order.grand_total:.2f}",
        "paymentMethod": payment.payment_method if payment else None,
        "paymentStatus": payment.payment_status if payment else None,
        "cancellationAllowed": cancellation_allowed,
        "estimatedDelivery": estimated_delivery(order),
        "review": _review_payload(review) if review else None,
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
                "changedAt": iso_utc(entry.changed_at),
                "note": entry.note,
            }
            for entry in history
        ],
        "trip": (
            {
                "id": trip.id,
                "status": trip_status,
                "deliveryType": trip.delivery_type,
                "openedAt": iso_utc(trip.opened_at),
                "closesAt": iso_utc(trip.closes_at),
                "orderCount": trip_order_count,
            }
            if trip is not None
            else None
        ),
    }


def _customer_order_payloads(
    customer_id: int,
    order_id: int | None = None,
    *,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], bool]:
    query = (
        db.select(CustomerOrder, Restaurant.name)
        .join(Restaurant, Restaurant.id == CustomerOrder.restaurant_id)
        .where(CustomerOrder.customer_user_id == customer_id)
        .order_by(CustomerOrder.placed_at.desc(), CustomerOrder.id.desc())
    )
    if order_id is not None:
        query = query.where(CustomerOrder.id == order_id)
    if limit is not None:
        query = query.offset(offset).limit(limit + 1)
    order_rows = db.session.execute(query).all()
    has_more = limit is not None and len(order_rows) > limit
    if has_more:
        order_rows = order_rows[:limit]
    if not order_rows:
        return [], False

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
    review_rows = (
        db.session.execute(db.select(CustomerReview).where(CustomerReview.order_id.in_(order_ids)))
        .scalars()
        .all()
    )

    items_by_order: dict[int, list[OrderItem]] = {}
    histories_by_order: dict[int, list[OrderStatusHistory]] = {}
    payments_by_order: dict[int, Payment] = {}
    trips_by_order: dict[int, DeliveryTrip] = {}
    trip_order_counts: dict[int, int] = {}
    reviews_by_order: dict[int, CustomerReview] = {}
    trip_ids: set[int] = set()
    for item in item_rows:
        items_by_order.setdefault(item.order_id, []).append(item)
    for entry in history_rows:
        histories_by_order.setdefault(entry.order_id, []).append(entry)
    for payment in payment_rows:
        payments_by_order[payment.order_id] = payment
    for review in review_rows:
        reviews_by_order[review.order_id] = review
    for membership, trip in trip_rows:
        trips_by_order[membership.order_id] = trip
        trip_ids.add(trip.id)
    if trip_ids:
        for trip_id, count in db.session.execute(
            db.select(TripOrder.trip_id, func.count())
            .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
            .where(
                TripOrder.trip_id.in_(trip_ids),
                CustomerOrder.order_status != "CANCELLED",
            )
            .group_by(TripOrder.trip_id)
        ):
            trip_order_counts[trip_id] = count

    payloads = [
        _order_payload(
            _OrderDetails(
                order=order,
                restaurant_name=restaurant_name,
                items=items_by_order.get(order.id, []),
                history=histories_by_order.get(order.id, []),
                payment=payments_by_order.get(order.id),
                trip=trips_by_order.get(order.id),
                trip_order_count=(
                    trip_order_counts.get(trips_by_order[order.id].id, 0)
                    if order.id in trips_by_order
                    else 0
                ),
                review=reviews_by_order.get(order.id),
            )
        )
        for order, restaurant_name in order_rows
    ]
    return payloads, has_more


@customer_orders_blueprint.get("")
@customer_required
def list_customer_orders(customer: User):
    paginated = "limit" in request.args or "offset" in request.args
    default_limit = DEFAULT_ORDER_PAGE_SIZE if paginated else MAX_ORDER_PAGE_SIZE
    try:
        if len(request.args.getlist("limit")) > 1 or len(request.args.getlist("offset")) > 1:
            raise ValueError
        limit = int(request.args.get("limit", str(default_limit)))
        offset = int(request.args.get("offset", "0"))
    except ValueError:
        return _error("Limit and offset must be integers.", 400)
    if not 1 <= limit <= MAX_ORDER_PAGE_SIZE or not 0 <= offset <= MAX_ORDER_OFFSET:
        return _error(
            f"Limit must be between 1 and {MAX_ORDER_PAGE_SIZE} and offset must be between "
            f"0 and {MAX_ORDER_OFFSET}.",
            400,
        )
    orders, has_more = _customer_order_payloads(customer.id, limit=limit, offset=offset)
    return jsonify(
        orders=orders,
        pagination={"limit": limit, "offset": offset, "hasMore": has_more},
    )


@customer_orders_blueprint.get("/<int:order_id>")
@customer_required
def get_customer_order(customer: User, order_id: int):
    orders, _ = _customer_order_payloads(customer.id, order_id)
    if not orders:
        return _error("Order not found.", 404)
    return jsonify(order=orders[0])


def _review_payload(review: CustomerReview) -> dict[str, Any]:
    return {
        "rating": review.rating,
        "comment": review.comment,
        "createdAt": iso_utc(review.created_at),
    }


def _parse_review(payload: Any) -> tuple[int, str]:
    if not isinstance(payload, dict):
        raise ValueError("A JSON object is required.")

    rating = payload.get("rating")
    if type(rating) is not int or not MIN_RATING <= rating <= MAX_RATING:
        raise ValueError(f"Rating must be a whole number from {MIN_RATING} to {MAX_RATING}.")

    comment = payload.get("comment", "")
    if comment is not None and not isinstance(comment, str):
        raise ValueError("Review comment must be text.")
    comment = comment.strip() if comment is not None else ""
    comment_length = utf16_length(comment)
    if comment_length is None:
        raise ValueError("Review comment must contain valid Unicode text.")
    if comment_length > MAX_COMMENT_LENGTH:
        raise ValueError(f"Review comment must be {MAX_COMMENT_LENGTH} characters or fewer.")
    return rating, comment


def _lock_owned_order(order_id: int, customer_id: int) -> CustomerOrder | None:
    return db.session.execute(
        db.select(CustomerOrder)
        .where(CustomerOrder.id == order_id, CustomerOrder.customer_user_id == customer_id)
        .with_for_update()
        .with_hint(CustomerOrder, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


@customer_orders_blueprint.post("/<int:order_id>/review")
@customer_required
def create_customer_order_review(customer: User, order_id: int):
    try:
        rating, comment = _parse_review(request.get_json(silent=True))
    except ValueError as error:
        return _error(str(error), 400)

    order = _lock_owned_order(order_id, customer.id)
    if order is None:
        return _error("Order not found.", 404)
    if order.order_status != "DELIVERED":
        return _error("Only delivered orders can be reviewed.", 409)

    existing = db.session.execute(
        db.select(CustomerReview).where(CustomerReview.order_id == order.id)
    ).scalar_one_or_none()
    if existing is not None:
        return _error("This order has already been reviewed.", 409)

    review = CustomerReview(
        order_id=order.id,
        customer_user_id=customer.id,
        restaurant_id=order.restaurant_id,
        rating=rating,
        comment=comment or None,
        created_at=utc_now(),
    )
    db.session.add(review)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return _error("This order has already been reviewed.", 409)
    return jsonify(review=_review_payload(review)), 201


@customer_orders_blueprint.post("/<int:order_id>/cancel")
@customer_required
def cancel_customer_order(customer: User, order_id: int):
    owned_order_id = db.session.execute(
        db.select(CustomerOrder.id).where(
            CustomerOrder.id == order_id, CustomerOrder.customer_user_id == customer.id
        )
    ).scalar_one_or_none()
    if owned_order_id is None:
        return _error("Order not found.", 404)
    # Lock the trip before its orders, matching rider and restaurant operations.
    trip = lock_trip_for_order(order_id)
    order = _lock_owned_order(order_id, customer.id)
    if order is None:
        return _error("Order not found.", 404)
    if order.order_status != "PLACED":
        return _error("Only placed orders can be cancelled.", 409)

    now = utc_now()
    if order.delivery_type == "SAVER" and (
        trip is None or trip.trip_status != "OPEN" or trip.closes_at <= now
    ):
        return _error("Saver orders can only be cancelled while their trip is open.", 409)

    payment = lock_payment(order.id)
    try:
        cancel_order_payment(order, payment)
    except PaymentProviderError:
        return _error(
            "The payment could not be cancelled or refunded. The order was not cancelled. "
            "Please try again.",
            503,
        )
    order.order_status = "CANCELLED"
    order.cancelled_at = now
    order.cancellation_reason = "Customer cancelled the order."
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
    if trip is not None:
        release_trip_without_remaining_orders(trip, now)
    db.session.commit()
    return jsonify(order={"id": order.id, "status": order.order_status})
