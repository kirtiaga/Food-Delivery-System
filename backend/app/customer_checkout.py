import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify
from sqlalchemy import delete, true
from sqlalchemy.exc import IntegrityError

from .authorization import customer_required
from .delivery_estimates import estimated_delivery, same_delivery_city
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
    User,
)
from .order_support import (
    EXPRESS_FEE,
    SAVER_FEE,
    ZERO_AMOUNT,
    _error,
    _get_cart,
    _json_object,
    _positive_id,
    address_location_precision,
    order_location_precision,
)
from .payment_expiry import payment_deadline
from .payments import online_payments_enabled
from .time_utils import iso_utc, utc_now
from .trip_matching import trip_for_order

orders_blueprint = Blueprint("orders", __name__)
MAX_ORDER_AMOUNT = Decimal("9999999999.99")


def delivery_city_error(address_city: City, restaurant: Restaurant) -> str | None:
    restaurant_city = db.session.get(City, restaurant.city_id)
    if same_delivery_city(address_city, restaurant_city):
        return None
    if restaurant_city is not None:
        return (
            f"This restaurant only delivers within {restaurant_city.name}. "
            "Choose a delivery address in that city."
        )
    return "Choose a delivery address in the same city as the restaurant."


def _expected_total(value: object) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        return None
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if not amount.is_finite() or amount < 0:
        return None
    return amount


def _load_customer_address(
    customer_id: int, address_id: int
) -> tuple[CustomerAddress, City] | None:
    return db.session.execute(
        db.select(CustomerAddress, City)
        .join(City, CustomerAddress.city_id == City.id)
        .where(
            CustomerAddress.id == address_id,
            CustomerAddress.customer_user_id == customer_id,
            CustomerAddress.is_active == true(),
            City.is_active == true(),
        )
        .with_hint(CustomerAddress, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).first()


def _load_checkout_cart(
    customer_id: int,
) -> tuple[CustomerCart | None, Restaurant | None, list[tuple[CustomerCartItem, MenuItem]]]:
    db.session.execute(
        db.select(User.id)
        .where(User.id == customer_id)
        .with_hint(User, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one()
    cart = _get_cart(customer_id)
    if cart is None:
        return None, None, []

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
        return cart, None, []

    cart_entries = db.session.execute(
        db.select(CustomerCartItem, MenuItem)
        .join(MenuItem, MenuItem.id == CustomerCartItem.menu_item_id)
        .where(CustomerCartItem.cart_id == cart.id)
        .order_by(CustomerCartItem.id)
        .with_hint(MenuItem, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).all()
    return cart, restaurant, cart_entries


def _checkout_totals(cart_entries: list, delivery_type: str) -> tuple[Decimal, Decimal, Decimal]:
    subtotal = sum(
        (menu_item.current_price * cart_item.quantity for cart_item, menu_item in cart_entries),
        ZERO_AMOUNT,
    ).quantize(Decimal("0.01"))
    delivery_fee = EXPRESS_FEE if delivery_type == "EXPRESS" else SAVER_FEE
    return subtotal, delivery_fee, subtotal + delivery_fee


def _create_order_records(
    *,
    customer: User,
    address: CustomerAddress,
    city: City,
    restaurant: Restaurant,
    cart_entries: list,
    delivery_type: str,
    subtotal: Decimal,
    delivery_fee: Decimal,
    grand_total: Decimal,
    now: datetime,
    payment_method: str = "COD",
) -> tuple[CustomerOrder, DeliveryTrip]:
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
        delivery_location_precision=address_location_precision(address),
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
            payment_method=payment_method,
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
    return order, trip_for_order(order=order, now=now)


def _order_payload(
    order: CustomerOrder,
    restaurant: Restaurant,
    delivery_fee: Decimal,
    grand_total: Decimal,
    trip_status: str,
    payment_method: str = "COD",
) -> dict:
    return {
        "id": order.id,
        "orderNumber": order.order_number,
        "status": order.order_status,
        "restaurant": restaurant.name,
        "deliveryType": order.delivery_type,
        "subtotal": f"{order.subtotal_amount:.2f}",
        "deliveryFee": f"{delivery_fee:.2f}",
        "grandTotal": f"{grand_total:.2f}",
        "paymentMethod": payment_method,
        "paymentStatus": "PENDING",
        "locationPrecision": order_location_precision(order),
        "paymentExpiresAt": (
            iso_utc(payment_deadline(order)) if payment_method == "ONLINE" else None
        ),
        "tripStatus": trip_status,
        "estimatedDelivery": estimated_delivery(order),
    }


@orders_blueprint.post("")
@customer_required
def place_customer_order(customer: User):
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
    if not isinstance(payment_method, str) or payment_method not in {"COD", "ONLINE"}:
        return _error("Payment method must be COD or ONLINE.", 400)
    if payment_method == "ONLINE" and not online_payments_enabled():
        return _error("Online payments are currently unavailable.", 400)
    expected_total = None
    if "expectedTotal" in payload:
        expected_total = _expected_total(payload["expectedTotal"])
        if expected_total is None:
            return _error("Expected total must be a valid non-negative amount.", 400)

    address_data = _load_customer_address(customer.id, address_id)
    if address_data is None:
        return _error("Delivery address not found or unavailable.", 404)
    address, city = address_data

    cart, restaurant, cart_entries = _load_checkout_cart(customer.id)
    if cart is None:
        return _error("Add items to your cart before placing an order.", 409)
    if restaurant is None:
        return _error("The restaurant is no longer available.", 409)
    if not cart_entries:
        return _error("Add items to your cart before placing an order.", 409)
    city_error = delivery_city_error(city, restaurant)
    if city_error is not None:
        return _error(city_error, 409)
    if any(
        cart_item.restaurant_id != restaurant.id
        or not menu_item.is_active
        or not menu_item.is_available
        for cart_item, menu_item in cart_entries
    ):
        return _error("One or more cart items are unavailable. Update your cart and retry.", 409)

    subtotal, delivery_fee, grand_total = _checkout_totals(cart_entries, delivery_type)
    if subtotal > MAX_ORDER_AMOUNT or grand_total > MAX_ORDER_AMOUNT:
        return _error(
            f"Order total cannot exceed {MAX_ORDER_AMOUNT:.2f}. Reduce your cart and retry.",
            400,
        )
    if expected_total is not None and expected_total != grand_total:
        return _error(
            f"Prices have changed. The current total is {grand_total:.2f}. "
            "Review your order and retry.",
            409,
        )
    now = utc_now()
    order, trip = _create_order_records(
        customer=customer,
        address=address,
        city=city,
        restaurant=restaurant,
        cart_entries=cart_entries,
        delivery_type=delivery_type,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        grand_total=grand_total,
        now=now,
        payment_method=payment_method,
    )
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
            order=_order_payload(
                order, restaurant, delivery_fee, grand_total, trip.trip_status, payment_method
            )
        ),
        201,
    )
