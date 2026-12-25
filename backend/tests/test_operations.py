from decimal import Decimal

import pytest
from werkzeug.security import generate_password_hash

from backend.app.extensions import db
from backend.app.models import (
    City,
    CustomerOrder,
    MenuItem,
    OrderItem,
    OrderStatusHistory,
    Payment,
    Restaurant,
    RestaurantUser,
    User,
)


def _create_restaurant_user(app):
    with app.app_context():
        user = User(
            full_name="Restaurant Manager",
            email="restaurant-manager@example.test",
            password_hash=generate_password_hash("correct-horse-7"),
            role="RESTAURANT",
            approval_status="APPROVED",
            is_active=True,
        )
        city = City(
            name="Jaipur",
            state_province="Rajasthan",
            country_code="IN",
            is_active=True,
        )
        db.session.add_all([user, city])
        db.session.flush()
        restaurant = Restaurant(
            city_id=city.id,
            name="Curry Corner",
            address_text="1 Sample Road",
            is_active=True,
        )
        db.session.add(restaurant)
        db.session.flush()
        db.session.add(
            RestaurantUser(restaurant_id=restaurant.id, user_id=user.id, staff_role="OWNER")
        )
        item = MenuItem(
            restaurant_id=restaurant.id,
            name="Masala Dosa",
            description="Fresh dosa",
            current_price=Decimal("90.00"),
            is_available=True,
            is_active=True,
        )
        db.session.add(item)
        db.session.commit()
        return restaurant.id, item.id


def _create_unowned_restaurant(app):
    with app.app_context():
        city = City(
            name="Pune",
            state_province="Maharashtra",
            country_code="IN",
            is_active=True,
        )
        db.session.add(city)
        db.session.flush()
        restaurant = Restaurant(
            city_id=city.id,
            name="Green Bowl",
            address_text="2 Sample Road",
            is_active=True,
        )
        db.session.add(restaurant)
        db.session.flush()
        item = MenuItem(
            restaurant_id=restaurant.id,
            name="Millet Bowl",
            description=None,
            current_price=Decimal("220.00"),
            is_available=True,
            is_active=True,
        )
        db.session.add(item)
        db.session.commit()
        return restaurant.id, item.id


def _create_order(app, restaurant_id, *, suffix):
    with app.app_context():
        customer = User(
            full_name="Demo Customer",
            email=f"customer-{suffix}@example.test",
            password_hash=generate_password_hash("correct-horse-7"),
            role="CUSTOMER",
            approval_status="APPROVED",
            is_active=True,
        )
        db.session.add(customer)
        db.session.flush()
        order = CustomerOrder(
            order_number=f"TEST-ORDER-{suffix}",
            customer_user_id=customer.id,
            restaurant_id=restaurant_id,
            delivery_type="EXPRESS",
            order_status="PLACED",
            subtotal_amount=Decimal("90.00"),
            delivery_fee=Decimal("40.00"),
            tax_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            delivery_address_snapshot="1 Customer Road",
            delivery_city_snapshot="Jaipur",
            delivery_latitude=Decimal("26.912400"),
            delivery_longitude=Decimal("75.787300"),
        )
        db.session.add(order)
        db.session.flush()
        db.session.add_all(
            [
                OrderItem(
                    order_id=order.id,
                    menu_item_id=None,
                    item_name_snapshot="Masala Dosa",
                    unit_price_snapshot=Decimal("90.00"),
                    quantity=1,
                ),
                Payment(
                    order_id=order.id,
                    payment_method="COD",
                    payment_status="PENDING",
                    amount=Decimal("130.00"),
                    currency_code="INR",
                ),
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=None,
                    to_status="PLACED",
                    note="Test order placed",
                ),
            ]
        )
        db.session.commit()
        return order.id


def _login(client, *, role="RESTAURANT", email="restaurant-manager@example.test"):
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "correct-horse-7"},
    )
    assert response.status_code == 200


def _csrf_headers(client):
    cookie = client.get_cookie("csrf_access_token")
    return {"X-CSRF-TOKEN": cookie.value} if cookie is not None else {}


def test_restaurant_can_list_add_and_update_menu_items(client, app):
    restaurant_id, menu_item_id = _create_restaurant_user(app)
    _login(client)

    response = client.get("/api/restaurant/menu")
    assert response.status_code == 200
    assert response.json["restaurants"] == [
        {
            "id": restaurant_id,
            "name": "Curry Corner",
            "items": [
                {
                    "id": menu_item_id,
                    "name": "Masala Dosa",
                    "description": "Fresh dosa",
                    "price": "90.00",
                    "available": True,
                }
            ],
        }
    ]

    response = client.post(
        "/api/restaurant/menu",
        json={
            "restaurantId": restaurant_id,
            "name": "Paneer Bowl",
            "description": "Seasonal vegetables and paneer",
            "price": "145.50",
        },
        headers=_csrf_headers(client),
    )
    assert response.status_code == 201
    assert response.json["item"]["price"] == "145.50"

    response = client.put(
        f"/api/restaurant/menu-items/{menu_item_id}",
        json={"price": "99.00"},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 200
    assert response.json["item"]["price"] == "99.00"
    with app.app_context():
        assert db.session.get(MenuItem, menu_item_id).current_price == Decimal("99.00")


def test_restaurant_cannot_list_or_change_another_restaurants_menu(client, app):
    owned_restaurant_id, _ = _create_restaurant_user(app)
    unowned_restaurant_id, unowned_item_id = _create_unowned_restaurant(app)
    _login(client)

    response = client.get("/api/restaurant/menu")
    assert [restaurant["id"] for restaurant in response.json["restaurants"]] == [
        owned_restaurant_id
    ]
    response = client.post(
        "/api/restaurant/menu",
        json={"restaurantId": unowned_restaurant_id, "name": "Unauthorized", "price": "5.00"},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 404
    response = client.put(
        f"/api/restaurant/menu-items/{unowned_item_id}",
        json={"price": "1.00"},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 404


@pytest.mark.parametrize("price", ["-1.00", "1.005", "100000000.00", "not-a-price", True])
def test_restaurant_rejects_invalid_menu_prices(client, app, price):
    restaurant_id, _ = _create_restaurant_user(app)
    _login(client)

    response = client.post(
        "/api/restaurant/menu",
        json={"restaurantId": restaurant_id, "name": "Test Item", "price": price},
        headers=_csrf_headers(client),
    )

    assert response.status_code == 400


def test_non_restaurant_cannot_manage_a_restaurant_menu(client, app):
    with app.app_context():
        user = User(
            full_name="Customer",
            email="customer@example.test",
            password_hash=generate_password_hash("correct-horse-7"),
            role="CUSTOMER",
            approval_status="APPROVED",
            is_active=True,
        )
        db.session.add(user)
        db.session.commit()
    _login(client, role="CUSTOMER", email="customer@example.test")

    response = client.get("/api/restaurant/menu")

    assert response.status_code == 403


def test_restaurant_can_view_progress_and_reject_orders(client, app):
    restaurant_id, _ = _create_restaurant_user(app)
    preparing_order_id = _create_order(app, restaurant_id, suffix="preparing")
    rejected_order_id = _create_order(app, restaurant_id, suffix="rejected")
    _login(client)

    response = client.get("/api/restaurant/orders")
    assert response.status_code == 200
    assert {order["id"] for order in response.json["orders"]} == {
        preparing_order_id,
        rejected_order_id,
    }
    assert response.json["orders"][0]["items"][0]["name"] == "Masala Dosa"

    response = client.patch(
        f"/api/orders/{preparing_order_id}/status",
        json={"status": "ACCEPTED"},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 200
    response = client.patch(
        f"/api/orders/{preparing_order_id}/status",
        json={"status": "PREPARING"},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 200
    response = client.patch(
        f"/api/orders/{rejected_order_id}/status",
        json={"status": "CANCELLED"},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 200

    with app.app_context():
        history = (
            db.session.execute(
                db.select(OrderStatusHistory)
                .where(OrderStatusHistory.order_id == preparing_order_id)
                .order_by(OrderStatusHistory.id)
            )
            .scalars()
            .all()
        )
        payment = db.session.execute(
            db.select(Payment).where(Payment.order_id == rejected_order_id)
        ).scalar_one()
        rejected_order = db.session.get(CustomerOrder, rejected_order_id)
        assert [entry.to_status for entry in history] == ["PLACED", "ACCEPTED", "PREPARING"]
        assert rejected_order.order_status == "CANCELLED"
        assert payment.payment_status == "CANCELLED"


def test_restaurant_cannot_change_unowned_order_or_skip_status(client, app):
    owned_restaurant_id, _ = _create_restaurant_user(app)
    unowned_restaurant_id, _ = _create_unowned_restaurant(app)
    owned_order_id = _create_order(app, owned_restaurant_id, suffix="owned")
    unowned_order_id = _create_order(app, unowned_restaurant_id, suffix="unowned")
    _login(client)

    response = client.patch(
        f"/api/orders/{unowned_order_id}/status",
        json={"status": "ACCEPTED"},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 404
    response = client.patch(
        f"/api/orders/{owned_order_id}/status",
        json={"status": "PREPARING"},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 409
