import math
import uuid
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import delete, func, true, update
from sqlalchemy.exc import IntegrityError

from .auth import current_user_from_token
from .extensions import db
from .models import (
    City,
    CustomerAddress,
    CustomerCart,
    CustomerCartItem,
    CustomerOrder,
    DeliveryTrip,
    MenuItem,
    OrderItem,
    OrderStatusHistory,
    Payment,
    Restaurant,
    TripOrder,
    User,
)

ordering_blueprint = Blueprint("ordering", __name__)
orders_blueprint = Blueprint("orders", __name__)
MAX_CART_QUANTITY = 99
EXPRESS_FEE = Decimal("40.00")
SAVER_FEE = Decimal("20.00")
ZERO_AMOUNT = Decimal("0.00")
COORDINATE_QUANTUM = Decimal("0.000001")
EARTH_RADIUS_METERS = 6_371_000
SAVER_RADIUS_METERS = 300
SAVER_BATCH_LIMIT = 4
SAVER_BATCH_WINDOW = timedelta(minutes=10)


def _json_object() -> dict[str, Any] | None:
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


def _customer_access_error() -> tuple[Response, int] | None:
    user: User | None = current_user_from_token()
    if user is None:
        return jsonify(error="The account is unavailable."), 401
    if user.role != "CUSTOMER":
        return jsonify(error="Customer access is required."), 403
    return None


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


def _address_payload(address: CustomerAddress, city: City) -> dict[str, Any]:
    return {
        "id": address.id,
        "label": address.label,
        "addressText": address.address_text,
        "city": city.name,
        "stateProvince": city.state_province,
        "isDefault": address.is_default,
    }


def _resolve_city(city_name: str, state_province: str) -> City | None:
    city = db.session.execute(
        db.select(City)
        .where(
            func.lower(City.name) == city_name.lower(),
            func.lower(City.state_province) == state_province.lower(),
            City.country_code == "IN",
        )
        .with_hint(City, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if city is not None:
        return city if city.is_active else None

    city = City(
        name=city_name,
        state_province=state_province,
        country_code="IN",
        is_active=True,
    )
    db.session.add(city)
    db.session.flush()
    return city


def _address_fields(payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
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
    if latitude is None or longitude is None:
        return None, "A valid delivery location is required to save this address."

    is_default = payload.get("isDefault", False)
    if not isinstance(is_default, bool):
        return None, "Default address selection must be true or false."

    return {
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
    if cart is None:
        return {"cart": None}

    restaurant_data = db.session.execute(
        db.select(Restaurant, City)
        .join(City, Restaurant.city_id == City.id)
        .where(Restaurant.id == cart.restaurant_id)
    ).first()
    if restaurant_data is None:
        return {"cart": None}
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
        }
    }


def _distance_meters(
    latitude_a: Decimal,
    longitude_a: Decimal,
    latitude_b: Decimal,
    longitude_b: Decimal,
) -> float:
    lat_a = math.radians(float(latitude_a))
    lat_b = math.radians(float(latitude_b))
    delta_lat = lat_b - lat_a
    delta_lon = math.radians(float(longitude_b - longitude_a))
    haversine = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat_a) * math.cos(lat_b) * math.sin(delta_lon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_METERS * math.asin(math.sqrt(min(1.0, haversine)))


def _trip_for_order(
    *,
    order: CustomerOrder,
    now: datetime,
) -> DeliveryTrip:
    if order.delivery_type == "EXPRESS":
        trip = DeliveryTrip(
            restaurant_id=order.restaurant_id,
            delivery_type="EXPRESS",
            trip_status="CLOSED",
            anchor_latitude=order.delivery_latitude,
            anchor_longitude=order.delivery_longitude,
            opened_at=now,
            closes_at=now,
            closed_at=now,
        )
        db.session.add(trip)
        db.session.flush()
        db.session.add(
            TripOrder(
                trip_id=trip.id,
                order_id=order.id,
                restaurant_id=order.restaurant_id,
                delivery_type=order.delivery_type,
                drop_sequence=1,
            )
        )
        return trip

    candidates = (
        db.session.execute(
            db.select(DeliveryTrip)
            .where(
                DeliveryTrip.restaurant_id == order.restaurant_id,
                DeliveryTrip.delivery_type == "SAVER",
                DeliveryTrip.trip_status == "OPEN",
                DeliveryTrip.closes_at > now,
            )
            .order_by(DeliveryTrip.opened_at, DeliveryTrip.id)
            .with_hint(DeliveryTrip, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        )
        .scalars()
        .all()
    )
    for trip in candidates:
        member_count = db.session.execute(
            db.select(func.count()).select_from(TripOrder).where(TripOrder.trip_id == trip.id)
        ).scalar_one()
        if member_count >= SAVER_BATCH_LIMIT:
            continue
        if trip.anchor_latitude is None or trip.anchor_longitude is None:
            continue
        distance = _distance_meters(
            trip.anchor_latitude,
            trip.anchor_longitude,
            order.delivery_latitude,
            order.delivery_longitude,
        )
        if distance <= SAVER_RADIUS_METERS:
            db.session.add(
                TripOrder(
                    trip_id=trip.id,
                    order_id=order.id,
                    restaurant_id=order.restaurant_id,
                    delivery_type=order.delivery_type,
                    drop_sequence=member_count + 1,
                )
            )
            if member_count + 1 == SAVER_BATCH_LIMIT:
                trip.trip_status = "CLOSED"
                trip.closed_at = now
            db.session.flush()
            return trip

    trip = DeliveryTrip(
        restaurant_id=order.restaurant_id,
        delivery_type="SAVER",
        trip_status="OPEN",
        anchor_latitude=order.delivery_latitude,
        anchor_longitude=order.delivery_longitude,
        opened_at=now,
        closes_at=now + SAVER_BATCH_WINDOW,
    )
    db.session.add(trip)
    db.session.flush()
    db.session.add(
        TripOrder(
            trip_id=trip.id,
            order_id=order.id,
            restaurant_id=order.restaurant_id,
            delivery_type=order.delivery_type,
            drop_sequence=1,
        )
    )
    return trip


@ordering_blueprint.get("/addresses")
@jwt_required()
def list_customer_addresses():
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
    rows = db.session.execute(
        db.select(CustomerAddress, City)
        .join(City, CustomerAddress.city_id == City.id)
        .where(
            CustomerAddress.customer_user_id == customer.id,
            CustomerAddress.is_active == true(),
        )
        .order_by(CustomerAddress.is_default.desc(), CustomerAddress.created_at, CustomerAddress.id)
    ).all()
    return jsonify(addresses=[_address_payload(address, city) for address, city in rows])


@ordering_blueprint.post("/addresses")
@jwt_required()
def create_customer_address():
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
    payload = _json_object()
    if payload is None:
        return _error("A JSON object is required.", 400)
    fields, error = _address_fields(payload)
    if error is not None:
        return _error(error, 400)
    assert fields is not None

    existing = db.session.execute(
        db.select(CustomerAddress).where(
            CustomerAddress.customer_user_id == customer.id,
            func.lower(CustomerAddress.label) == fields["label"].lower(),
        )
    ).scalar_one_or_none()
    if existing is not None and existing.is_active:
        return _error("An active address already uses that label.", 409)

    try:
        city = _resolve_city(fields["city_name"], fields["state_province"])
        if city is None:
            return _error("This city is not currently accepting delivery addresses.", 400)
        if fields["is_default"]:
            _set_default_address(customer.id, None)
        if existing is None:
            address = CustomerAddress(
                customer_user_id=customer.id,
                city_id=city.id,
                label=fields["label"],
                address_text=fields["address_text"],
                latitude=fields["latitude"],
                longitude=fields["longitude"],
                is_default=fields["is_default"],
                is_active=True,
            )
            db.session.add(address)
        else:
            address = existing
            address.city_id = city.id
            address.address_text = fields["address_text"]
            address.latitude = fields["latitude"]
            address.longitude = fields["longitude"]
            address.is_default = fields["is_default"]
            address.is_active = True
        db.session.flush()
        if fields["is_default"]:
            _set_default_address(customer.id, address.id)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return (
            jsonify(error="The address could not be saved because its label is already in use."),
            409,
        )

    return jsonify(address=_address_payload(address, city)), 201


@ordering_blueprint.put("/addresses/<int:address_id>")
@jwt_required()
def update_customer_address(address_id: int):
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
    address = db.session.execute(
        db.select(CustomerAddress)
        .where(
            CustomerAddress.id == address_id,
            CustomerAddress.customer_user_id == customer.id,
            CustomerAddress.is_active == true(),
        )
        .with_hint(CustomerAddress, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if address is None:
        return _error("Address not found.", 404)
    payload = _json_object()
    if payload is None:
        return _error("A JSON object is required.", 400)
    fields, error = _address_fields(payload)
    if error is not None:
        return _error(error, 400)
    assert fields is not None

    duplicate = db.session.execute(
        db.select(CustomerAddress.id).where(
            CustomerAddress.customer_user_id == customer.id,
            func.lower(CustomerAddress.label) == fields["label"].lower(),
            CustomerAddress.id != address.id,
        )
    ).scalar_one_or_none()
    if duplicate is not None:
        return _error("An address already uses that label.", 409)
    try:
        city = _resolve_city(fields["city_name"], fields["state_province"])
        if city is None:
            return _error("This city is not currently accepting delivery addresses.", 400)
        address.label = fields["label"]
        address.address_text = fields["address_text"]
        address.city_id = city.id
        address.latitude = fields["latitude"]
        address.longitude = fields["longitude"]
        if fields["is_default"]:
            _set_default_address(customer.id, address.id)
        else:
            address.is_default = False
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return (
            jsonify(error="The address could not be updated because its label is already in use."),
            409,
        )
    return jsonify(address=_address_payload(address, city))


@ordering_blueprint.delete("/addresses/<int:address_id>")
@jwt_required()
def deactivate_customer_address(address_id: int):
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
    address = db.session.execute(
        db.select(CustomerAddress)
        .where(
            CustomerAddress.id == address_id,
            CustomerAddress.customer_user_id == customer.id,
            CustomerAddress.is_active == true(),
        )
        .with_hint(CustomerAddress, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if address is None:
        return _error("Address not found.", 404)

    was_default = address.is_default
    address.is_active = False
    address.is_default = False
    if was_default:
        next_address = (
            db.session.execute(
                db.select(CustomerAddress)
                .where(
                    CustomerAddress.customer_user_id == customer.id,
                    CustomerAddress.id != address.id,
                    CustomerAddress.is_active == true(),
                )
                .order_by(CustomerAddress.created_at, CustomerAddress.id)
            )
            .scalars()
            .first()
        )
        if next_address is not None:
            next_address.is_default = True
    db.session.commit()
    return jsonify(message="Address removed.")


@ordering_blueprint.get("/cart")
@jwt_required()
def get_customer_cart():
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
    return jsonify(**_cart_payload(_get_cart(customer.id)))


@ordering_blueprint.post("/cart/items")
@jwt_required()
def add_customer_cart_item():
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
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
        cart_item.updated_at = datetime.now(UTC).replace(tzinfo=None)
    cart.updated_at = datetime.now(UTC).replace(tzinfo=None)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="The cart changed while adding this item. Please retry."), 409
    return jsonify(**_cart_payload(cart))


@ordering_blueprint.put("/cart/items/<int:menu_item_id>")
@jwt_required()
def update_customer_cart_item(menu_item_id: int):
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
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
    cart_item.updated_at = datetime.now(UTC).replace(tzinfo=None)
    cart.updated_at = datetime.now(UTC).replace(tzinfo=None)
    db.session.commit()
    return jsonify(**_cart_payload(cart))


@ordering_blueprint.delete("/cart/items/<int:menu_item_id>")
@jwt_required()
def remove_customer_cart_item(menu_item_id: int):
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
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


@ordering_blueprint.delete("/cart")
@jwt_required()
def clear_customer_cart():
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
    cart = _get_cart(customer.id)
    if cart is not None:
        db.session.execute(delete(CustomerCartItem).where(CustomerCartItem.cart_id == cart.id))
        db.session.delete(cart)
        db.session.commit()
    return jsonify(cart=None)


def _iso_utc(value: datetime | None) -> str | None:
    return value.isoformat() + "Z" if value is not None else None


def _customer_order_payload(
    order: CustomerOrder,
    restaurant_name: str,
    items: list[OrderItem],
    history: list[OrderStatusHistory],
    payment: Payment | None,
    trip: DeliveryTrip | None,
    trip_order_count: int,
) -> dict[str, Any]:
    now = datetime.now(UTC).replace(tzinfo=None)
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
        _customer_order_payload(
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


@orders_blueprint.get("")
@jwt_required()
def list_customer_orders():
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
    return jsonify(orders=_customer_order_payloads(customer.id))


@orders_blueprint.get("/<int:order_id>")
@jwt_required()
def get_customer_order(order_id: int):
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
    orders = _customer_order_payloads(customer.id, order_id)
    if not orders:
        return _error("Order not found.", 404)
    return jsonify(order=orders[0])


@orders_blueprint.post("/<int:order_id>/cancel")
@jwt_required()
def cancel_customer_order(order_id: int):
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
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
    now = datetime.now(UTC).replace(tzinfo=None)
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


@orders_blueprint.post("")
@jwt_required()
def place_customer_order():
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error
    customer = current_user_from_token()
    payload = _json_object()
    if payload is None:
        return _error("A JSON object is required.", 400)
    address_id = _positive_id(payload.get("addressId"))
    if address_id is None:
        return _error("Choose a valid delivery address.", 400)
    delivery_type = payload.get("deliveryType")
    if not isinstance(delivery_type, str) or delivery_type not in {"EXPRESS", "SAVER"}:
        return _error("Delivery type must be EXPRESS or SAVER.", 400)
    payment_method = payload.get("paymentMethod", "COD")
    if payment_method != "COD":
        return _error("Only cash on delivery is currently supported.", 400)

    address_data = db.session.execute(
        db.select(CustomerAddress, City)
        .join(City, CustomerAddress.city_id == City.id)
        .where(
            CustomerAddress.id == address_id,
            CustomerAddress.customer_user_id == customer.id,
            CustomerAddress.is_active == true(),
            City.is_active == true(),
        )
        .with_hint(CustomerAddress, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).first()
    if address_data is None:
        return _error("Delivery address not found or unavailable.", 404)
    address, city = address_data

    db.session.execute(
        db.select(User.id)
        .where(User.id == customer.id)
        .with_hint(User, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one()
    cart = _get_cart(customer.id)
    if cart is None:
        return _error("Add items to your cart before placing an order.", 409)

    restaurant = db.session.execute(
        db.select(Restaurant)
        .join(City, Restaurant.city_id == City.id)
        .where(
            Restaurant.id == cart.restaurant_id,
            Restaurant.is_active == true(),
            City.is_active == true(),
        )
        .with_hint(Restaurant, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if restaurant is None:
        return _error("The restaurant is no longer available.", 409)

    cart_entries = db.session.execute(
        db.select(CustomerCartItem, MenuItem)
        .join(MenuItem, MenuItem.id == CustomerCartItem.menu_item_id)
        .where(CustomerCartItem.cart_id == cart.id)
        .order_by(CustomerCartItem.id)
        .with_hint(MenuItem, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).all()
    if not cart_entries:
        return _error("Add items to your cart before placing an order.", 409)
    if any(
        cart_item.restaurant_id != restaurant.id
        or not menu_item.is_active
        or not menu_item.is_available
        for cart_item, menu_item in cart_entries
    ):
        return _error("One or more cart items are unavailable. Update your cart and retry.", 409)

    subtotal = sum(
        (menu_item.current_price * cart_item.quantity for cart_item, menu_item in cart_entries),
        ZERO_AMOUNT,
    ).quantize(Decimal("0.01"))
    delivery_fee = EXPRESS_FEE if delivery_type == "EXPRESS" else SAVER_FEE
    grand_total = subtotal + delivery_fee
    now = datetime.now(UTC).replace(tzinfo=None)
    order = CustomerOrder(
        order_number=f"FD-{uuid.uuid4().hex[:24].upper()}",
        customer_user_id=customer.id,
        restaurant_id=restaurant.id,
        customer_address_id=address.id,
        delivery_type=delivery_type,
        order_status="PLACED",
        subtotal_amount=subtotal,
        delivery_fee=delivery_fee,
        tax_amount=ZERO_AMOUNT,
        discount_amount=ZERO_AMOUNT,
        delivery_address_snapshot=address.address_text,
        delivery_city_snapshot=city.name,
        delivery_latitude=address.latitude,
        delivery_longitude=address.longitude,
        placed_at=now,
    )
    db.session.add(order)
    db.session.flush()

    db.session.add_all(
        [
            OrderItem(
                order_id=order.id,
                menu_item_id=menu_item.id,
                item_name_snapshot=menu_item.name,
                unit_price_snapshot=menu_item.current_price,
                quantity=cart_item.quantity,
            )
            for cart_item, menu_item in cart_entries
        ]
    )
    db.session.add(
        Payment(
            order_id=order.id,
            payment_method="COD",
            payment_status="PENDING",
            amount=grand_total,
            currency_code="INR",
        )
    )
    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            changed_by_user_id=None,
            from_status=None,
            to_status="PLACED",
            changed_at=now,
            note="Customer order placed.",
        )
    )
    trip = _trip_for_order(order=order, now=now)
    db.session.execute(delete(CustomerCartItem).where(CustomerCartItem.cart_id == cart.id))
    db.session.delete(cart)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return (
            jsonify(error="The order could not be placed because the cart changed. Please retry."),
            409,
        )

    return (
        jsonify(
            order={
                "id": order.id,
                "orderNumber": order.order_number,
                "status": order.order_status,
                "restaurant": restaurant.name,
                "deliveryType": order.delivery_type,
                "subtotal": f"{subtotal:.2f}",
                "deliveryFee": f"{delivery_fee:.2f}",
                "grandTotal": f"{grand_total:.2f}",
                "paymentMethod": "COD",
                "paymentStatus": "PENDING",
                "tripStatus": trip.trip_status,
            }
        ),
        201,
    )
