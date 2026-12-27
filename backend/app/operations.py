from datetime import UTC, datetime
from enum import StrEnum

from flask import Blueprint, jsonify, request
from sqlalchemy import func, true
from sqlalchemy.exc import IntegrityError

from .authorization import restaurant_required
from .extensions import db
from .models import (
    CustomerOrder,
    DeliveryTrip,
    MenuItem,
    OrderItem,
    OrderStatusHistory,
    Payment,
    Restaurant,
    RestaurantUser,
    TripOrder,
    User,
)
from .operations_validation import menu_item_fields, menu_item_updates
from .order_support import order_location_precision
from .payments import (
    PaymentProviderError,
    cancel_order_payment,
    lock_payment,
    unpaid_online_orders,
)
from .trip_matching import lock_trip_for_order, release_trip_without_remaining_orders

restaurant_operations_blueprint = Blueprint("restaurant_operations", __name__)
restaurant_orders_blueprint = Blueprint("restaurant_orders", __name__)
KITCHEN_ORDER_STATUSES = ("PLACED", "ACCEPTED", "PREPARING", "PREPARED")


class OrderStatus(StrEnum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    PREPARED = "PREPARED"
    CANCELLED = "CANCELLED"
    DELIVERED = "DELIVERED"


ORDER_STATUS_TRANSITIONS = {
    OrderStatus.PLACED: frozenset({OrderStatus.ACCEPTED, OrderStatus.CANCELLED}),
    OrderStatus.ACCEPTED: frozenset({OrderStatus.PREPARING}),
    OrderStatus.PREPARING: frozenset({OrderStatus.PREPARED}),
    OrderStatus.PREPARED: frozenset(),
    OrderStatus.CANCELLED: frozenset(),
    OrderStatus.DELIVERED: frozenset(),
}
RESTAURANT_ORDER_ACTIONS = frozenset().union(*ORDER_STATUS_TRANSITIONS.values())


def _order_payload(order: CustomerOrder, restaurant_name: str, items: list[OrderItem]) -> dict:
    return {
        "id": order.id,
        "orderNumber": order.order_number,
        "status": order.order_status,
        "deliveryType": order.delivery_type,
        "placedAt": order.placed_at.isoformat() + "Z",
        "deliveryAddress": order.delivery_address_snapshot,
        "deliveryCity": order.delivery_city_snapshot,
        "locationPrecision": order_location_precision(order),
        "restaurant": restaurant_name,
        "subtotal": f"{order.subtotal_amount:.2f}",
        "deliveryFee": f"{order.delivery_fee:.2f}",
        "grandTotal": f"{order.grand_total:.2f}",
        "items": [
            {
                "name": item.item_name_snapshot,
                "quantity": item.quantity,
                "unitPrice": f"{item.unit_price_snapshot:.2f}",
                "lineTotal": f"{item.line_total:.2f}",
            }
            for item in items
        ],
    }


def _restaurant_menu_payload(restaurant: Restaurant, items: list[MenuItem]) -> dict:
    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "items": [
            {
                "id": item.id,
                "name": item.name,
                "description": item.description,
                "price": f"{item.current_price:.2f}",
                "available": item.is_available,
            }
            for item in items
        ],
    }


@restaurant_operations_blueprint.get("/menu")
@restaurant_required
def list_restaurant_menus(user: User):

    restaurants = (
        db.session.execute(
            db.select(Restaurant)
            .join(RestaurantUser, RestaurantUser.restaurant_id == Restaurant.id)
            .where(RestaurantUser.user_id == user.id, Restaurant.is_active == true())
            .order_by(func.lower(Restaurant.name), Restaurant.id)
        )
        .scalars()
        .all()
    )
    restaurant_ids = [restaurant.id for restaurant in restaurants]
    menu_items = (
        db.session.execute(
            db.select(MenuItem)
            .where(MenuItem.restaurant_id.in_(restaurant_ids), MenuItem.is_active == true())
            .order_by(func.lower(MenuItem.name), MenuItem.id)
        )
        .scalars()
        .all()
        if restaurant_ids
        else []
    )
    items_by_restaurant: dict[int, list[MenuItem]] = {}
    for item in menu_items:
        items_by_restaurant.setdefault(item.restaurant_id, []).append(item)

    return jsonify(
        restaurants=[
            _restaurant_menu_payload(restaurant, items_by_restaurant.get(restaurant.id, []))
            for restaurant in restaurants
        ]
    )


@restaurant_operations_blueprint.post("/menu")
@restaurant_required
def create_restaurant_menu_item(user: User):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required."), 400
    fields, error = menu_item_fields(payload, include_restaurant_id=True)
    if fields is None:
        return jsonify(error=error), 400
    restaurant_id = fields["restaurant_id"]

    restaurant = db.session.execute(
        db.select(Restaurant)
        .join(RestaurantUser, RestaurantUser.restaurant_id == Restaurant.id)
        .where(
            Restaurant.id == restaurant_id,
            RestaurantUser.user_id == user.id,
            Restaurant.is_active == true(),
        )
        .with_hint(Restaurant, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if restaurant is None:
        return jsonify(error="Restaurant not found."), 404

    duplicate = db.session.execute(
        db.select(MenuItem.id).where(
            MenuItem.restaurant_id == restaurant.id,
            MenuItem.is_active == true(),
            func.lower(MenuItem.name) == fields["name"].lower(),
        )
    ).first()
    if duplicate is not None:
        return jsonify(error="A menu item with that name already exists."), 409

    item = MenuItem(
        restaurant_id=restaurant.id,
        name=fields["name"],
        description=fields["description"],
        current_price=fields["price"],
        is_available=True,
        is_active=True,
    )
    db.session.add(item)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="The menu item could not be added. Check its name and try again."), 409

    return (
        jsonify(item={"id": item.id, "name": item.name, "price": f"{item.current_price:.2f}"}),
        201,
    )


def _lock_owned_menu_item(user: User, menu_item_id: int) -> MenuItem | None:
    restaurant_id = db.session.execute(
        db.select(MenuItem.restaurant_id)
        .join(RestaurantUser, RestaurantUser.restaurant_id == MenuItem.restaurant_id)
        .join(Restaurant, Restaurant.id == MenuItem.restaurant_id)
        .where(
            MenuItem.id == menu_item_id,
            MenuItem.is_active == true(),
            RestaurantUser.user_id == user.id,
            Restaurant.is_active == true(),
        )
    ).scalar_one_or_none()
    if restaurant_id is None:
        return None

    # Serialize menu changes with menu creation and checkout for this restaurant.
    restaurant = db.session.execute(
        db.select(Restaurant)
        .where(Restaurant.id == restaurant_id, Restaurant.is_active == true())
        .with_hint(Restaurant, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if restaurant is None:
        return None
    return db.session.execute(
        db.select(MenuItem)
        .where(
            MenuItem.id == menu_item_id,
            MenuItem.restaurant_id == restaurant_id,
            MenuItem.is_active == true(),
        )
        .with_hint(MenuItem, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


@restaurant_operations_blueprint.put("/menu-items/<int:menu_item_id>")
@restaurant_required
def update_restaurant_menu_item_price(user: User, menu_item_id: int):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required."), 400
    fields, error = menu_item_updates(payload)
    if fields is None:
        return jsonify(error=error), 400

    item = _lock_owned_menu_item(user, menu_item_id)
    if item is None:
        return jsonify(error="Menu item not found."), 404

    if "name" in fields:
        duplicate = db.session.execute(
            db.select(MenuItem.id).where(
                MenuItem.restaurant_id == item.restaurant_id,
                MenuItem.id != item.id,
                MenuItem.is_active == true(),
                func.lower(MenuItem.name) == fields["name"].lower(),
            )
        ).first()
        if duplicate is not None:
            db.session.rollback()
            return jsonify(error="A menu item with that name already exists."), 409

    for field, value in fields.items():
        setattr(item, field, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return (
            jsonify(error="The menu item could not be updated. Check its name and try again."),
            409,
        )
    result = {"id": item.id, "name": item.name, "price": f"{item.current_price:.2f}"}
    if set(payload) != {"price"}:
        result.update(description=item.description, available=item.is_available)
    return jsonify(item=result)


@restaurant_operations_blueprint.delete("/menu-items/<int:menu_item_id>")
@restaurant_required
def delete_restaurant_menu_item(user: User, menu_item_id: int):
    item = _lock_owned_menu_item(user, menu_item_id)
    if item is None:
        return jsonify(error="Menu item not found."), 404
    item.is_active = False
    db.session.commit()
    return jsonify(item={"id": item.id, "name": item.name, "active": False})


menu_items_blueprint = Blueprint("menu_items", __name__)
menu_items_blueprint.add_url_rule(
    "/<int:menu_item_id>",
    endpoint="update_menu_item",
    view_func=update_restaurant_menu_item_price,
    methods=["PUT"],
)


def _restaurant_order_payloads(rows) -> list[dict]:
    order_ids = [order.id for order, _ in rows]
    item_rows = (
        db.session.execute(
            db.select(OrderItem).where(OrderItem.order_id.in_(order_ids)).order_by(OrderItem.id)
        )
        .scalars()
        .all()
        if order_ids
        else []
    )
    items_by_order: dict[int, list[OrderItem]] = {}
    for item in item_rows:
        items_by_order.setdefault(item.order_id, []).append(item)

    trips_by_order: dict[int, DeliveryTrip] = {}
    counts: dict[int, int] = {}
    if order_ids:
        for membership, trip in db.session.execute(
            db.select(TripOrder, DeliveryTrip)
            .join(DeliveryTrip, DeliveryTrip.id == TripOrder.trip_id)
            .where(TripOrder.order_id.in_(order_ids))
        ):
            trips_by_order[membership.order_id] = trip
        trip_ids = {trip.id for trip in trips_by_order.values()}
        if trip_ids:
            counts = {
                trip_id: count
                for trip_id, count in db.session.execute(
                    db.select(TripOrder.trip_id, func.count())
                    .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
                    .where(
                        TripOrder.trip_id.in_(trip_ids),
                        CustomerOrder.order_status != "CANCELLED",
                    )
                    .group_by(TripOrder.trip_id)
                )
            }

    payments_by_order = (
        {
            payment.order_id: payment
            for payment in db.session.execute(
                db.select(Payment).where(Payment.order_id.in_(order_ids))
            ).scalars()
        }
        if order_ids
        else {}
    )
    now = datetime.now(UTC).replace(tzinfo=None)
    payloads = []
    for order, restaurant_name in rows:
        payload = _order_payload(order, restaurant_name, items_by_order.get(order.id, []))
        payment = payments_by_order.get(order.id)
        payload["paymentMethod"] = payment.payment_method if payment else None
        payload["paymentStatus"] = payment.payment_status if payment else None
        trip = trips_by_order.get(order.id)
        if trip is None:
            payload["trip"] = None
        else:
            status = trip.trip_status
            if status == "OPEN" and trip.closes_at <= now:
                status = "CLOSED"
            payload["trip"] = {
                "id": trip.id,
                "status": status,
                "deliveryType": trip.delivery_type,
                "closesAt": trip.closes_at.isoformat() + "Z",
                "orderCount": counts.get(trip.id, 0),
            }
        payloads.append(payload)
    return payloads


def _restaurant_orders_query(user: User, statuses: tuple[str, ...]):
    return (
        db.select(CustomerOrder, Restaurant.name)
        .join(RestaurantUser, RestaurantUser.restaurant_id == CustomerOrder.restaurant_id)
        .join(Restaurant, Restaurant.id == CustomerOrder.restaurant_id)
        .where(
            RestaurantUser.user_id == user.id,
            Restaurant.is_active == true(),
            CustomerOrder.order_status.in_(statuses),
        )
        .order_by(CustomerOrder.placed_at.desc(), CustomerOrder.id.desc())
    )


@restaurant_operations_blueprint.get("/orders")
@restaurant_required
def list_restaurant_orders(user: User):
    rows = db.session.execute(_restaurant_orders_query(user, KITCHEN_ORDER_STATUSES)).all()
    return jsonify(orders=_restaurant_order_payloads(rows))


@restaurant_operations_blueprint.get("/orders/history")
@restaurant_required
def list_restaurant_order_history(user: User):
    rows = db.session.execute(
        _restaurant_orders_query(user, ("DELIVERED", "OUT_FOR_DELIVERY", "CANCELLED")).limit(50)
    ).all()
    return jsonify(orders=_restaurant_order_payloads(rows))


@restaurant_operations_blueprint.patch("/trips/<int:trip_id>/status")
@restaurant_required
def change_restaurant_trip_status(user: User, trip_id: int):
    payload = request.get_json(silent=True)
    target = payload.get("status") if isinstance(payload, dict) else None
    if not isinstance(target, str) or target not in {"ACCEPTED", "PREPARING", "PREPARED"}:
        return jsonify(error="Choose ACCEPTED, PREPARING, or PREPARED."), 400

    trip = db.session.execute(
        db.select(DeliveryTrip)
        .join(RestaurantUser, RestaurantUser.restaurant_id == DeliveryTrip.restaurant_id)
        .join(Restaurant, Restaurant.id == DeliveryTrip.restaurant_id)
        .where(
            DeliveryTrip.id == trip_id,
            RestaurantUser.user_id == user.id,
            Restaurant.is_active == true(),
        )
        .with_for_update()
        .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if trip is None:
        return jsonify(error="Trip not found."), 404

    orders = (
        db.session.execute(
            db.select(CustomerOrder)
            .join(TripOrder, TripOrder.order_id == CustomerOrder.id)
            .where(
                TripOrder.trip_id == trip.id,
                CustomerOrder.order_status != "CANCELLED",
            )
            .order_by(CustomerOrder.id)
            .with_for_update()
            .with_hint(CustomerOrder, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
            .execution_options(populate_existing=True)
        )
        .scalars()
        .all()
    )
    target_status = OrderStatus(target)
    if (
        not orders
        or trip.trip_status in {"COMPLETED", "CANCELLED", "IN_PROGRESS"}
        or any(
            order.order_status not in ORDER_STATUS_TRANSITIONS
            or target_status not in ORDER_STATUS_TRANSITIONS[OrderStatus(order.order_status)]
            for order in orders
        )
    ):
        db.session.rollback()
        return (
            jsonify(
                error=f"Every active order in the trip must be able to move to {target}. "
                "No orders were changed."
            ),
            409,
        )

    if unpaid_online_orders([order.id for order in orders]):
        db.session.rollback()
        return (
            jsonify(
                error="Every online order in the trip must be paid before it can be accepted "
                "or prepared. No orders were changed."
            ),
            409,
        )

    now = datetime.now(UTC).replace(tzinfo=None)
    for order in orders:
        previous_status = order.order_status
        order.order_status = target
        db.session.add(
            OrderStatusHistory(
                order_id=order.id,
                changed_by_user_id=user.id,
                from_status=previous_status,
                to_status=target,
                changed_at=now,
            )
        )
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="The trip orders could not be updated. Refresh and try again."), 409
    return jsonify(
        trip={"id": trip.id, "status": trip.trip_status},
        orders=[{"id": order.id, "status": order.order_status} for order in orders],
    )


@restaurant_orders_blueprint.patch("/<int:order_id>/status")
@restaurant_required
def change_restaurant_order_status(user: User, order_id: int):
    payload = request.get_json(silent=True)
    target = payload.get("status") if isinstance(payload, dict) else None
    if not isinstance(target, str) or target not in RESTAURANT_ORDER_ACTIONS:
        return jsonify(error="Choose a valid restaurant order action."), 400
    target_status = OrderStatus(target)

    owned_order_id = db.session.execute(
        db.select(CustomerOrder.id)
        .join(RestaurantUser, RestaurantUser.restaurant_id == CustomerOrder.restaurant_id)
        .join(Restaurant, Restaurant.id == CustomerOrder.restaurant_id)
        .where(
            CustomerOrder.id == order_id,
            RestaurantUser.user_id == user.id,
            Restaurant.is_active == true(),
        )
    ).scalar_one_or_none()
    if owned_order_id is None:
        return jsonify(error="Order not found."), 404
    trip = lock_trip_for_order(order_id)

    order = db.session.execute(
        db.select(CustomerOrder)
        .join(RestaurantUser, RestaurantUser.restaurant_id == CustomerOrder.restaurant_id)
        .join(Restaurant, Restaurant.id == CustomerOrder.restaurant_id)
        .where(
            CustomerOrder.id == order_id,
            RestaurantUser.user_id == user.id,
            Restaurant.is_active == true(),
        )
        .with_for_update()
        .with_hint(CustomerOrder, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if order is None:
        return jsonify(error="Order not found."), 404

    if order.order_status == "OUT_FOR_DELIVERY" or target_status not in (
        ORDER_STATUS_TRANSITIONS[OrderStatus(order.order_status)]
    ):
        return jsonify(error=f"An order in {order.order_status} cannot move to {target}."), 409

    if target_status in {
        OrderStatus.ACCEPTED,
        OrderStatus.PREPARING,
        OrderStatus.PREPARED,
    } and unpaid_online_orders([order.id]):
        db.session.rollback()
        return (
            jsonify(error="This online order must be paid before it can be accepted or prepared."),
            409,
        )

    if target_status is OrderStatus.CANCELLED:
        payment = lock_payment(order.id)
        try:
            cancel_order_payment(order, payment)
        except PaymentProviderError:
            db.session.rollback()
            return (
                jsonify(
                    error="The payment could not be cancelled or refunded. "
                    "The order was not rejected. Please try again."
                ),
                503,
            )

    previous_status = order.order_status
    now = datetime.now(UTC).replace(tzinfo=None)
    order.order_status = target_status.value
    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            changed_by_user_id=user.id,
            from_status=previous_status,
            to_status=target_status.value,
            changed_at=now,
            note="Restaurant rejected the order." if target == "CANCELLED" else None,
        )
    )
    if target_status is OrderStatus.CANCELLED:
        order.cancelled_at = now
        order.cancellation_reason = "Restaurant rejected the order."
        if trip is not None:
            release_trip_without_remaining_orders(trip, now)
    db.session.commit()
    return jsonify(order={"id": order.id, "status": order.order_status})
