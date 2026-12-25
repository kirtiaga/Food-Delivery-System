from datetime import UTC, datetime
from enum import StrEnum

from flask import Blueprint, jsonify, request
from sqlalchemy import func, true
from sqlalchemy.exc import IntegrityError

from .authorization import restaurant_required
from .extensions import db
from .models import (
    CustomerOrder,
    MenuItem,
    OrderItem,
    OrderStatusHistory,
    Payment,
    Restaurant,
    RestaurantUser,
    User,
)
from .operations_validation import menu_item_fields, menu_price

restaurant_operations_blueprint = Blueprint("restaurant_operations", __name__)
restaurant_orders_blueprint = Blueprint("restaurant_orders", __name__)
ACTIVE_ORDER_STATUSES = ("PLACED", "ACCEPTED", "PREPARING")


class OrderStatus(StrEnum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    CANCELLED = "CANCELLED"
    DELIVERED = "DELIVERED"


ORDER_STATUS_TRANSITIONS = {
    OrderStatus.PLACED: frozenset({OrderStatus.ACCEPTED, OrderStatus.CANCELLED}),
    OrderStatus.ACCEPTED: frozenset({OrderStatus.PREPARING}),
    OrderStatus.PREPARING: frozenset(),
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
            func.lower(MenuItem.name) == fields["name"].lower(),
        )
    ).scalar_one_or_none()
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


@restaurant_operations_blueprint.put("/menu-items/<int:menu_item_id>")
@restaurant_required
def update_restaurant_menu_item_price(user: User, menu_item_id: int):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required."), 400
    price = menu_price(payload.get("price"))
    if price is None:
        return jsonify(error="Enter a valid price with up to two decimal places."), 400

    item = db.session.execute(
        db.select(MenuItem)
        .join(RestaurantUser, RestaurantUser.restaurant_id == MenuItem.restaurant_id)
        .join(Restaurant, Restaurant.id == MenuItem.restaurant_id)
        .where(
            MenuItem.id == menu_item_id,
            MenuItem.is_active == true(),
            RestaurantUser.user_id == user.id,
            Restaurant.is_active == true(),
        )
        .with_hint(MenuItem, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if item is None:
        return jsonify(error="Menu item not found."), 404

    item.current_price = price
    db.session.commit()
    return jsonify(item={"id": item.id, "name": item.name, "price": f"{item.current_price:.2f}"})


@restaurant_operations_blueprint.get("/orders")
@restaurant_required
def list_restaurant_orders(user: User):

    rows = db.session.execute(
        db.select(CustomerOrder, Restaurant.name)
        .join(RestaurantUser, RestaurantUser.restaurant_id == CustomerOrder.restaurant_id)
        .join(Restaurant, Restaurant.id == CustomerOrder.restaurant_id)
        .where(
            RestaurantUser.user_id == user.id,
            Restaurant.is_active == true(),
            CustomerOrder.order_status.in_(ACTIVE_ORDER_STATUSES),
        )
        .order_by(CustomerOrder.placed_at.desc(), CustomerOrder.id.desc())
    ).all()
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

    return jsonify(
        orders=[
            _order_payload(order, restaurant_name, items_by_order.get(order.id, []))
            for order, restaurant_name in rows
        ]
    )


@restaurant_orders_blueprint.patch("/<int:order_id>/status")
@restaurant_required
def change_restaurant_order_status(user: User, order_id: int):
    payload = request.get_json(silent=True)
    target = payload.get("status") if isinstance(payload, dict) else None
    if not isinstance(target, str) or target not in RESTAURANT_ORDER_ACTIONS:
        return jsonify(error="Choose a valid restaurant order action."), 400
    target_status = OrderStatus(target)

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
    ).scalar_one_or_none()
    if order is None:
        return jsonify(error="Order not found."), 404

    current_status = OrderStatus(order.order_status)
    if target_status not in ORDER_STATUS_TRANSITIONS[current_status]:
        return jsonify(error=f"An order in {order.order_status} cannot move to {target}."), 409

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
        payment = db.session.execute(
            db.select(Payment).where(Payment.order_id == order.id).with_for_update()
        ).scalar_one_or_none()
        if payment is not None and payment.payment_status == "PENDING":
            payment.payment_status = "CANCELLED"
    db.session.commit()
    return jsonify(order={"id": order.id, "status": order.order_status})
