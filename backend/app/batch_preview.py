from flask import Blueprint, jsonify
from sqlalchemy import true

from .authorization import customer_required
from .customer_checkout import delivery_city_error
from .delivery_estimates import delivery_estimates
from .extensions import db
from .models import City, CustomerAddress, CustomerCart, CustomerCartItem, Restaurant, User
from .order_support import (
    EXPRESS_FEE,
    SAVER_FEE,
    _error,
    _json_object,
    _positive_id,
    address_location_precision,
)
from .time_utils import iso_utc, utc_now
from .trip_matching import find_saver_trip

batch_preview_blueprint = Blueprint("batch_preview", __name__)


@batch_preview_blueprint.post("/check")
@customer_required
def check_delivery_batch(customer: User):
    payload = _json_object()
    if payload is None:
        return _error("A JSON object is required.", 400)
    address_id = _positive_id(payload.get("addressId"))
    if address_id is None:
        return _error("Choose a valid delivery address.", 400)

    address_data = db.session.execute(
        db.select(CustomerAddress, City)
        .join(City, CustomerAddress.city_id == City.id)
        .where(
            CustomerAddress.id == address_id,
            CustomerAddress.customer_user_id == customer.id,
            CustomerAddress.is_active == true(),
            City.is_active == true(),
        )
    ).first()
    if address_data is None:
        return _error("Delivery address not found or unavailable.", 404)
    address, city = address_data

    cart = db.session.execute(
        db.select(CustomerCart).where(CustomerCart.customer_user_id == customer.id)
    ).scalar_one_or_none()
    if cart is None:
        return _error("Add items to your cart before checking delivery.", 409)
    cart_item = db.session.execute(
        db.select(CustomerCartItem.id).where(CustomerCartItem.cart_id == cart.id).limit(1)
    ).first()
    if cart_item is None:
        return _error("Add items to your cart before checking delivery.", 409)

    restaurant = db.session.execute(
        db.select(Restaurant)
        .join(City, Restaurant.city_id == City.id)
        .where(
            Restaurant.id == cart.restaurant_id,
            Restaurant.is_active == true(),
            City.is_active == true(),
        )
    ).scalar_one_or_none()
    if restaurant is None:
        return _error("The restaurant is no longer available.", 409)
    city_error = delivery_city_error(city, restaurant)
    if city_error is not None:
        return _error(city_error, 409)

    match = find_saver_trip(
        restaurant_id=restaurant.id,
        latitude=address.latitude,
        longitude=address.longitude,
        now=utc_now(),
        lock=False,
        precision=address_location_precision(address),
    )
    # The count is the number of existing non-cancelled orders in the matching batch.
    saver = {
        "willJoinBatch": match is not None,
        "orderCount": match[1] if match is not None else 0,
        "closesAt": iso_utc(match[0].closes_at) if match is not None else None,
    }
    return jsonify(
        saver=saver,
        estimates=delivery_estimates(),
        deliveryFees={"EXPRESS": f"{EXPRESS_FEE:.2f}", "SAVER": f"{SAVER_FEE:.2f}"},
    )
