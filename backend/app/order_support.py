from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from flask import Response, current_app, jsonify, request
from sqlalchemy import true, update

from .city_services import get_or_create_city
from .delivery_estimates import delivery_estimates
from .extensions import db
from .models import City, CustomerAddress, CustomerCart, CustomerCartItem, MenuItem, Restaurant

MAX_CART_QUANTITY = 99
EXPRESS_FEE = Decimal("40.00")
SAVER_FEE = Decimal("20.00")
ZERO_AMOUNT = Decimal("0.00")
COORDINATE_QUANTUM = Decimal("0.000001")


def get_or_create_customer_city(city_name: str, state_province: str) -> City | None:
    return get_or_create_city(
        city_name, state_province, new_city_is_active=True, allow_inactive=False
    )


def _json_object() -> dict[str, Any] | None:
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


def _error(message: str, status: int) -> tuple[Response, int]:
    db.session.rollback()
    return jsonify(error=message), status


def _positive_id(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and value.isdecimal():
        parsed = int(value)
    else:
        return None
    return parsed if parsed > 0 else None


def _quantity(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 1 <= value <= MAX_CART_QUANTITY else None


def _coordinate(value: object, *, minimum: Decimal, maximum: Decimal) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        coordinate = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    if not coordinate.is_finite() or not minimum <= coordinate <= maximum:
        return None
    return coordinate.quantize(COORDINATE_QUANTUM, rounding=ROUND_HALF_UP)


def address_location_precision(address: CustomerAddress) -> str | None:
    if address.latitude is None or address.longitude is None:
        return "NONE"
    return address.location_precision


def order_location_precision(order) -> str | None:
    if order.delivery_latitude is None or order.delivery_longitude is None:
        return "NONE"
    return order.delivery_location_precision


def _address_payload(address: CustomerAddress, city: City) -> dict[str, Any]:
    return {
        "id": address.id,
        "label": address.label,
        "addressText": address.address_text,
        "city": city.name,
        "stateProvince": city.state_province,
        "isDefault": address.is_default,
        "locationPrecision": address_location_precision(address),
    }


def _address_fields(
    payload: dict[str, Any], *, lookup_location: bool = False
) -> tuple[dict[str, Any] | None, str | None]:
    label = payload.get("label")
    address_text = payload.get("addressText")
    city_name = payload.get("city")
    state_province = payload.get("stateProvince")
    if not isinstance(label, str) or not 1 <= len(label.strip()) <= 50:
        return None, "Address label must be between 1 and 50 characters."
    if not isinstance(address_text, str) or not 1 <= len(address_text.strip()) <= 500:
        return None, "Address must be between 1 and 500 characters."
    if not isinstance(city_name, str) or not 1 <= len(city_name.strip()) <= 100:
        return None, "City must be between 1 and 100 characters."
    if not isinstance(state_province, str) or not 1 <= len(state_province.strip()) <= 100:
        return None, "State or province must be between 1 and 100 characters."
    latitude = _coordinate(payload.get("latitude"), minimum=Decimal("-90"), maximum=Decimal("90"))
    longitude = _coordinate(
        payload.get("longitude"),
        minimum=Decimal("-180"),
        maximum=Decimal("180"),
    )
    if not lookup_location and (latitude is None or longitude is None):
        return None, "A valid delivery location is required to save this address."

    is_default = payload.get("isDefault", False)
    if not isinstance(is_default, bool):
        return None, "Default address selection must be true or false."

    location_precision = "EXACT"
    if "locationPrecision" in payload and not lookup_location:
        location_precision = payload["locationPrecision"]
        if location_precision not in ("EXACT", "APPROXIMATE"):
            return None, "Location precision must be EXACT or APPROXIMATE."

    return {
        "location_precision": location_precision,
        "label": label.strip(),
        "address_text": address_text.strip(),
        "city_name": city_name.strip(),
        "state_province": state_province.strip(),
        "latitude": latitude,
        "longitude": longitude,
        "is_default": is_default,
    }, None


def _set_default_address(customer_id: int, address_id: int | None) -> None:
    db.session.execute(
        update(CustomerAddress)
        .where(
            CustomerAddress.customer_user_id == customer_id,
            CustomerAddress.is_active == true(),
        )
        .values(is_default=False)
    )
    if address_id is not None:
        db.session.execute(
            update(CustomerAddress).where(CustomerAddress.id == address_id).values(is_default=True)
        )


def _get_cart(customer_id: int) -> CustomerCart | None:
    return db.session.execute(
        db.select(CustomerCart)
        .where(CustomerCart.customer_user_id == customer_id)
        .with_hint(CustomerCart, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()


def _cart_payload(cart: CustomerCart | None) -> dict[str, Any]:
    configuration = {
        "maxItemQuantity": MAX_CART_QUANTITY,
        "deliveryFees": {
            "EXPRESS": f"{EXPRESS_FEE:.2f}",
            "SAVER": f"{SAVER_FEE:.2f}",
        },
        "deliveryEstimates": delivery_estimates(),
        "onlinePaymentsEnabled": bool(
            str(current_app.config.get("STRIPE_SECRET_KEY") or "").strip()
            and str(current_app.config.get("STRIPE_WEBHOOK_SECRET") or "").strip()
        ),
    }
    if cart is None:
        return {"cart": None, "configuration": configuration}

    restaurant_data = db.session.execute(
        db.select(Restaurant, City)
        .join(City, Restaurant.city_id == City.id)
        .where(Restaurant.id == cart.restaurant_id)
    ).first()
    if restaurant_data is None:
        return {"cart": None, "configuration": configuration}
    restaurant, city = restaurant_data
    entries = db.session.execute(
        db.select(CustomerCartItem, MenuItem)
        .join(MenuItem, MenuItem.id == CustomerCartItem.menu_item_id)
        .where(CustomerCartItem.cart_id == cart.id)
        .order_by(CustomerCartItem.id)
    ).all()
    items = []
    subtotal = ZERO_AMOUNT
    item_count = 0
    for cart_item, menu_item in entries:
        line_total = menu_item.current_price * cart_item.quantity
        subtotal += line_total
        item_count += cart_item.quantity
        items.append(
            {
                "menuItemId": menu_item.id,
                "name": menu_item.name,
                "description": menu_item.description,
                "price": f"{menu_item.current_price:.2f}",
                "quantity": cart_item.quantity,
                "available": bool(menu_item.is_active and menu_item.is_available),
            }
        )

    return {
        "configuration": configuration,
        "cart": {
            "restaurant": {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": city.name,
                "stateProvince": city.state_province,
            },
            "items": items,
            "itemCount": item_count,
            "subtotal": f"{subtotal:.2f}",
        },
    }
