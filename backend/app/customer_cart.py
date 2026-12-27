from flask import Blueprint, jsonify
from sqlalchemy import delete, func, true
from sqlalchemy.exc import IntegrityError

from .authorization import customer_required
from .extensions import db
from .models import City, CustomerCart, CustomerCartItem, MenuItem, Restaurant, User
from .order_support import (
    MAX_CART_QUANTITY,
    _cart_payload,
    _error,
    _get_cart,
    _json_object,
    _positive_id,
    _quantity,
)
from .time_utils import utc_now

customer_cart_blueprint = Blueprint("customer_cart", __name__)


@customer_cart_blueprint.get("/cart")
@customer_required
def get_customer_cart(customer: User):
    return jsonify(**_cart_payload(_get_cart(customer.id)))


@customer_cart_blueprint.post("/cart/items")
@customer_required
def add_customer_cart_item(customer: User):
    payload = _json_object()
    if payload is None:
        return _error("A JSON object is required.", 400)
    restaurant_id = _positive_id(payload.get("restaurantId"))
    menu_item_id = _positive_id(payload.get("menuItemId"))
    quantity = _quantity(payload.get("quantity", 1))
    if restaurant_id is None or menu_item_id is None:
        return _error("Restaurant and menu item identifiers must be positive integers.", 400)
    if quantity is None:
        return _error(f"Quantity must be between 1 and {MAX_CART_QUANTITY}.", 400)

    db.session.execute(
        db.select(User.id)
        .where(User.id == customer.id)
        .with_hint(User, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one()
    restaurant_data = db.session.execute(
        db.select(Restaurant, City)
        .join(City, Restaurant.city_id == City.id)
        .where(
            Restaurant.id == restaurant_id,
            Restaurant.is_active == true(),
            City.is_active == true(),
        )
        .with_hint(Restaurant, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).first()
    if restaurant_data is None:
        return _error("Restaurant is not currently available.", 404)

    menu_item = db.session.execute(
        db.select(MenuItem)
        .where(
            MenuItem.id == menu_item_id,
            MenuItem.restaurant_id == restaurant_id,
            MenuItem.is_active == true(),
            MenuItem.is_available == true(),
        )
        .with_hint(MenuItem, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if menu_item is None:
        return _error("Menu item is unavailable or does not belong to this restaurant.", 409)

    cart = _get_cart(customer.id)
    if cart is not None and cart.restaurant_id != restaurant_id:
        return _error(
            "Your cart already contains items from another restaurant. "
            "Clear it before switching restaurants.",
            409,
        )
    if cart is None:
        cart = CustomerCart(customer_user_id=customer.id, restaurant_id=restaurant_id)
        db.session.add(cart)
        db.session.flush()

    cart_item = db.session.execute(
        db.select(CustomerCartItem)
        .where(
            CustomerCartItem.cart_id == cart.id,
            CustomerCartItem.menu_item_id == menu_item_id,
        )
        .with_hint(CustomerCartItem, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    next_quantity = quantity + (cart_item.quantity if cart_item is not None else 0)
    if next_quantity > MAX_CART_QUANTITY:
        return _error(f"An item quantity cannot exceed {MAX_CART_QUANTITY}.", 400)
    if cart_item is None:
        db.session.add(
            CustomerCartItem(
                cart_id=cart.id,
                restaurant_id=restaurant_id,
                menu_item_id=menu_item_id,
                quantity=next_quantity,
            )
        )
    else:
        cart_item.quantity = next_quantity
        cart_item.updated_at = utc_now()
    cart.updated_at = utc_now()
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="The cart changed while adding this item. Please retry."), 409
    return jsonify(**_cart_payload(cart))


@customer_cart_blueprint.put("/cart/items/<int:menu_item_id>")
@customer_required
def update_customer_cart_item(menu_item_id: int, customer: User):
    payload = _json_object()
    quantity = _quantity(payload.get("quantity")) if payload is not None else None
    if quantity is None:
        return _error(f"Quantity must be between 1 and {MAX_CART_QUANTITY}.", 400)
    cart = _get_cart(customer.id)
    if cart is None:
        return _error("Cart not found.", 404)
    cart_item = db.session.execute(
        db.select(CustomerCartItem).where(
            CustomerCartItem.cart_id == cart.id,
            CustomerCartItem.menu_item_id == menu_item_id,
        )
    ).scalar_one_or_none()
    if cart_item is None:
        return _error("Cart item not found.", 404)
    cart_item.quantity = quantity
    cart_item.updated_at = utc_now()
    cart.updated_at = utc_now()
    db.session.commit()
    return jsonify(**_cart_payload(cart))


@customer_cart_blueprint.delete("/cart/items/<int:menu_item_id>")
@customer_required
def remove_customer_cart_item(menu_item_id: int, customer: User):
    cart = _get_cart(customer.id)
    if cart is None:
        return _error("Cart not found.", 404)
    cart_item = db.session.execute(
        db.select(CustomerCartItem).where(
            CustomerCartItem.cart_id == cart.id,
            CustomerCartItem.menu_item_id == menu_item_id,
        )
    ).scalar_one_or_none()
    if cart_item is None:
        return _error("Cart item not found.", 404)
    db.session.delete(cart_item)
    db.session.flush()
    remaining_items = db.session.execute(
        db.select(func.count())
        .select_from(CustomerCartItem)
        .where(CustomerCartItem.cart_id == cart.id)
    ).scalar_one()
    if remaining_items == 0:
        db.session.delete(cart)
        cart = None
    db.session.commit()
    return jsonify(**_cart_payload(cart))


@customer_cart_blueprint.delete("/cart")
@customer_required
def clear_customer_cart(customer: User):
    cart = _get_cart(customer.id)
    if cart is not None:
        db.session.execute(delete(CustomerCartItem).where(CustomerCartItem.cart_id == cart.id))
        db.session.delete(cart)
        db.session.commit()
    return jsonify(cart=None)
