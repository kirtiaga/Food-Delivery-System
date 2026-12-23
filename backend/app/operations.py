from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, true
from sqlalchemy.exc import IntegrityError

from .auth import current_user_from_token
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

restaurant_operations_blueprint = Blueprint("restaurant_operations", __name__)
restaurant_orders_blueprint = Blueprint("restaurant_orders", __name__)
ACTIVE_ORDER_STATUSES = ("PLACED", "ACCEPTED", "PREPARING")
MAX_MENU_PRICE = Decimal("99999999.99")
CENT = Decimal("0.01")


def _restaurant_user() -> User | None:
    user = current_user_from_token()
    return user if user is not None and user.role == "RESTAURANT" else None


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


def _menu_price(value: object) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        price = Decimal(str(value))
        if not price.is_finite() or price < 0 or price > MAX_MENU_PRICE:
            return None
        quantized_price = price.quantize(CENT)
    except (InvalidOperation, ValueError):
        return None
    if price != quantized_price:
        return None
    return quantized_price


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
@jwt_required()
def list_restaurant_menus():
    user = _restaurant_user()
    if user is None:
        return jsonify(error="Approved restaurant access is required."), 403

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
@jwt_required()
def create_restaurant_menu_item():
    user = _restaurant_user()
    if user is None:
        return jsonify(error="Approved restaurant access is required."), 403
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required."), 400
    restaurant_id = payload.get("restaurantId")
    if isinstance(restaurant_id, bool) or not isinstance(restaurant_id, int) or restaurant_id <= 0:
        return jsonify(error="Choose a valid restaurant."), 400
    name = payload.get("name")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 150:
        return jsonify(error="Menu item name must be between 1 and 150 characters."), 400
    description = payload.get("description", "")
    if description is None:
        description = ""
    if not isinstance(description, str) or len(description.strip()) > 500:
        return jsonify(error="Menu item description must be 500 characters or fewer."), 400
    price = _menu_price(payload.get("price"))
    if price is None:
        return jsonify(error="Enter a valid price with up to two decimal places."), 400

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
            func.lower(MenuItem.name) == name.strip().lower(),
        )
    ).scalar_one_or_none()
    if duplicate is not None:
        return jsonify(error="A menu item with that name already exists."), 409

    item = MenuItem(
        restaurant_id=restaurant.id,
        name=name.strip(),
        description=description.strip() or None,
        current_price=price,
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
@jwt_required()
def update_restaurant_menu_item_price(menu_item_id: int):
    user = _restaurant_user()
    if user is None:
        return jsonify(error="Approved restaurant access is required."), 403
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required."), 400
    price = _menu_price(payload.get("price"))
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
@jwt_required()
def list_restaurant_orders():
    user = _restaurant_user()
    if user is None:
        return jsonify(error="Approved restaurant access is required."), 403

    rows = db.session.execute(
        db.select(CustomerOrder, Restaurant.name)
        .join(RestaurantUser, RestaurantUser.restaurant_id == CustomerOrder.restaurant_id)
        .join(Restaurant, Restaurant.id == CustomerOrder.restaurant_id)
        .where(
            RestaurantUser.user_id == user.id,
            Restaurant.is_active.is_(True),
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
@jwt_required()
def change_restaurant_order_status(order_id: int):
    user = _restaurant_user()
    if user is None:
        return jsonify(error="Approved restaurant access is required."), 403
    payload = request.get_json(silent=True)
    target = payload.get("status") if isinstance(payload, dict) else None
    if target not in {"ACCEPTED", "PREPARING", "CANCELLED"}:
        return jsonify(error="Choose a valid restaurant order action."), 400

    order = db.session.execute(
        db.select(CustomerOrder)
        .join(RestaurantUser, RestaurantUser.restaurant_id == CustomerOrder.restaurant_id)
        .join(Restaurant, Restaurant.id == CustomerOrder.restaurant_id)
        .where(
            CustomerOrder.id == order_id,
            RestaurantUser.user_id == user.id,
            Restaurant.is_active.is_(True),
        )
        .with_for_update()
        .with_hint(CustomerOrder, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if order is None:
        return jsonify(error="Order not found."), 404

    allowed = {"PLACED": {"ACCEPTED", "CANCELLED"}, "ACCEPTED": {"PREPARING"}}
    if target not in allowed.get(order.order_status, set()):
        return jsonify(error=f"An order in {order.order_status} cannot move to {target}."), 409

    previous_status = order.order_status
    now = datetime.now(UTC).replace(tzinfo=None)
    order.order_status = target
    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            changed_by_user_id=user.id,
            from_status=previous_status,
            to_status=target,
            changed_at=now,
            note="Restaurant rejected the order." if target == "CANCELLED" else None,
        )
    )
    if target == "CANCELLED":
        payment = db.session.execute(
            db.select(Payment).where(Payment.order_id == order.id).with_for_update()
        ).scalar_one_or_none()
        if payment is not None and payment.payment_status == "PENDING":
            payment.payment_status = "CANCELLED"
    db.session.commit()
    return jsonify(order={"id": order.id, "status": order.order_status})
