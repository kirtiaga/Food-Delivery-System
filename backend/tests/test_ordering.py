from datetime import timedelta
from decimal import Decimal

import pytest
from werkzeug.security import generate_password_hash

from backend.app.extensions import db
from backend.app.models import (
    City,
    CustomerAddress,
    CustomerCart,
    CustomerCartItem,
    CustomerOrder,
    CustomerReview,
    DeliveryTrip,
    MenuItem,
    OrderItem,
    OrderStatusHistory,
    Payment,
    Restaurant,
    TripOrder,
    User,
)


def _create_user(app, *, role="CUSTOMER", email=None):
    with app.app_context():
        user = User(
            full_name=f"Test {role.title()}",
            email=email or f"{role.lower()}@example.test",
            password_hash=generate_password_hash("correct-horse-7"),
            role=role,
            approval_status="APPROVED",
            is_active=True,
        )
        db.session.add(user)
        db.session.commit()
        return user.id


def _login(client, *, role="CUSTOMER", email=None):
    response = client.post(
        "/api/auth/login",
        json={
            "email": email or f"{role.lower()}@example.test",
            "password": "correct-horse-7",
        },
    )
    assert response.status_code == 200


def _csrf_headers(client):
    csrf_cookie = client.get_cookie("csrf_access_token")
    return {"X-CSRF-TOKEN": csrf_cookie.value} if csrf_cookie is not None else {}


def _post(client, path, *, json):
    return client.post(path, json=json, headers=_csrf_headers(client))


def _put(client, path, *, json):
    return client.put(path, json=json, headers=_csrf_headers(client))


def _delete(client, path):
    return client.delete(path, headers=_csrf_headers(client))


def _create_restaurant(app, name="Curry Corner", *, city_name="Jaipur"):
    with app.app_context():
        city = City(
            name=city_name,
            state_province="Rajasthan",
            country_code="IN",
            is_active=True,
        )
        db.session.add(city)
        db.session.flush()
        restaurant = Restaurant(
            city_id=city.id,
            name=name,
            address_text=f"1 {name} Road",
            is_active=True,
        )
        db.session.add(restaurant)
        db.session.flush()
        menu_item = MenuItem(
            restaurant_id=restaurant.id,
            name="Paneer Bowl",
            description="Paneer with rice",
            current_price=Decimal("125.50"),
            is_available=True,
            is_active=True,
        )
        unavailable_item = MenuItem(
            restaurant_id=restaurant.id,
            name="Sold Out Dosa",
            current_price=Decimal("90.00"),
            is_available=False,
            is_active=True,
        )
        db.session.add_all([menu_item, unavailable_item])
        db.session.commit()
        return restaurant.id, menu_item.id, unavailable_item.id


def _create_address(
    app,
    customer_id,
    *,
    label="Home",
    city_name="Jaipur",
    latitude=Decimal("26.912400"),
    longitude=Decimal("75.787300"),
    is_default=True,
):
    with app.app_context():
        city = db.session.execute(
            db.select(City).where(City.name == city_name)
        ).scalar_one()
        address = CustomerAddress(
            customer_user_id=customer_id,
            city_id=city.id,
            label=label,
            address_text=f"12 {label} Road",
            latitude=latitude,
            longitude=longitude,
            is_default=is_default,
            is_active=True,
        )
        db.session.add(address)
        db.session.commit()
        return address.id


def _add_to_cart(client, restaurant_id, menu_item_id, quantity=1):
    return _post(
        client,
        "/api/customer/cart/items",
        json={
            "restaurantId": restaurant_id,
            "menuItemId": menu_item_id,
            "quantity": quantity,
        },
    )


def _place_order(client, address_id, delivery_type="EXPRESS"):
    return _post(
        client,
        "/api/orders",
        json={"addressId": address_id, "deliveryType": delivery_type},
    )


def test_customer_saves_address_without_exposing_coordinates(client, app):
    customer_id = _create_user(app)
    _login(client)
    response = _post(
        client,
        "/api/customer/addresses",
        json={
            "label": "Home",
            "addressText": "12 Example Road",
            "city": "Jaipur",
            "stateProvince": "Rajasthan",
            "latitude": 26.9124,
            "longitude": 75.7873,
            "isDefault": True,
        },
    )

    assert response.status_code == 201
    assert response.json["address"]["label"] == "Home"
    assert response.json["address"]["city"] == "Jaipur"
    assert "latitude" not in response.json["address"]
    assert "longitude" not in response.json["address"]
    addresses = client.get("/api/customer/addresses")
    assert len(addresses.json["addresses"]) == 1
    assert addresses.json["addresses"][0]["isDefault"] is True
    with app.app_context():
        address = db.session.execute(
            db.select(CustomerAddress).where(
                CustomerAddress.customer_user_id == customer_id
            )
        ).scalar_one()
        assert address.latitude == Decimal("26.912400")


@pytest.mark.parametrize(
    ("latitude", "longitude"),
    [(None, 75.0), (91, 75.0), (26.0, -181), ("not-a-coordinate", 75.0), (True, 75.0)],
)
def test_customer_address_requires_valid_delivery_location(
    client, app, latitude, longitude
):
    _create_user(app)
    _login(client)
    response = _post(
        client,
        "/api/customer/addresses",
        json={
            "label": "Home",
            "addressText": "12 Example Road",
            "city": "Jaipur",
            "stateProvince": "Rajasthan",
            "latitude": latitude,
            "longitude": longitude,
        },
    )

    assert response.status_code == 400
    assert "location" in response.json["error"].lower()


def test_address_list_and_update_are_isolated_to_the_owner(client, app):
    first_customer_id = _create_user(app, email="first@example.test")
    second_customer_id = _create_user(app, email="second@example.test")
    restaurant_id, _, _ = _create_restaurant(app)
    address_id = _create_address(app, first_customer_id)
    _login(client, email="second@example.test")

    assert client.get("/api/customer/addresses").json["addresses"] == []
    update_response = _put(
        client,
        f"/api/customer/addresses/{address_id}",
        json={
            "label": "Work",
            "addressText": "13 Other Road",
            "city": "Jaipur",
            "stateProvince": "Rajasthan",
            "latitude": 26.9,
            "longitude": 75.8,
        },
    )
    delete_response = _delete(client, f"/api/customer/addresses/{address_id}")
    cart_response = _add_to_cart(client, restaurant_id, 999999)

    assert update_response.status_code == 404
    assert delete_response.status_code == 404
    assert cart_response.status_code == 409
    assert second_customer_id != first_customer_id


def test_customer_can_update_default_and_deactivate_address(client, app):
    customer_id = _create_user(app)
    _create_restaurant(app)
    home_id = _create_address(app, customer_id)
    work_id = _create_address(app, customer_id, label="Work", is_default=False)
    _login(client)

    update_response = _put(
        client,
        f"/api/customer/addresses/{work_id}",
        json={
            "label": "Work",
            "addressText": "20 Office Road",
            "city": "Jaipur",
            "stateProvince": "Rajasthan",
            "latitude": 26.91,
            "longitude": 75.79,
            "isDefault": True,
        },
    )
    delete_response = _delete(client, f"/api/customer/addresses/{work_id}")

    assert update_response.status_code == 200
    assert update_response.json["address"]["isDefault"] is True
    assert delete_response.status_code == 200
    active = client.get("/api/customer/addresses").json["addresses"]
    assert [address["id"] for address in active] == [home_id]
    assert active[0]["isDefault"] is True


def test_cart_persists_updates_and_rejects_unavailable_or_other_restaurant_items(
    client,
    app,
):
    _create_user(app)
    restaurant_id, menu_item_id, unavailable_item_id = _create_restaurant(app)
    other_restaurant_id, other_item_id, _ = _create_restaurant(
        app,
        name="Green Bowl",
        city_name="Udaipur",
    )
    _login(client)

    added = _add_to_cart(client, restaurant_id, menu_item_id, quantity=2)
    incremented = _add_to_cart(client, restaurant_id, menu_item_id, quantity=1)
    unavailable = _add_to_cart(client, restaurant_id, unavailable_item_id)
    other_restaurant = _add_to_cart(client, other_restaurant_id, other_item_id)
    persisted = client.get("/api/customer/cart")

    assert added.status_code == 200
    assert added.json["cart"]["subtotal"] == "251.00"
    assert incremented.json["cart"]["items"][0]["quantity"] == 3
    assert unavailable.status_code == 409
    assert other_restaurant.status_code == 409
    assert persisted.json["cart"]["items"][0]["quantity"] == 3

    updated = _put(
        client,
        f"/api/customer/cart/items/{menu_item_id}",
        json={"quantity": 2},
    )
    removed = _delete(client, f"/api/customer/cart/items/{menu_item_id}")

    assert updated.json["cart"]["subtotal"] == "251.00"
    assert removed.json["cart"] is None


def test_customer_can_clear_cart_and_cart_is_role_protected(client, app):
    _create_user(app, email="customer@example.test")
    _create_user(app, role="RESTAURANT", email="restaurant@example.test")
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    assert client.get("/api/customer/cart").status_code == 401

    _login(client, email="customer@example.test")
    assert _add_to_cart(client, restaurant_id, menu_item_id).status_code == 200
    assert _delete(client, "/api/customer/cart").json["cart"] is None
    _login(client, role="RESTAURANT", email="restaurant@example.test")
    assert client.get("/api/customer/cart").status_code == 403


def test_express_order_uses_server_prices_and_persists_order_payment_and_trip(
    client,
    app,
):
    customer_id = _create_user(app)
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    address_id = _create_address(app, customer_id)
    _login(client)
    _add_to_cart(client, restaurant_id, menu_item_id, quantity=2)

    response = _post(
        client,
        "/api/orders",
        json={
            "addressId": address_id,
            "deliveryType": "EXPRESS",
            "paymentMethod": "COD",
            "subtotal": "0.01",
            "deliveryFee": "0.01",
            "grandTotal": "0.02",
        },
    )

    assert response.status_code == 201
    order_data = response.json["order"]
    assert order_data["subtotal"] == "251.00"
    assert order_data["deliveryFee"] == "40.00"
    assert order_data["grandTotal"] == "291.00"
    assert order_data["status"] == "PLACED"
    assert order_data["paymentStatus"] == "PENDING"
    assert order_data["tripStatus"] == "CLOSED"
    assert client.get("/api/customer/cart").json["cart"] is None
    with app.app_context():
        order = db.session.execute(
            db.select(CustomerOrder).where(
                CustomerOrder.order_number == order_data["orderNumber"]
            )
        ).scalar_one()
        items = (
            db.session.execute(
                db.select(OrderItem).where(OrderItem.order_id == order.id)
            )
            .scalars()
            .all()
        )
        payment = db.session.execute(
            db.select(Payment).where(Payment.order_id == order.id)
        ).scalar_one()
        trip_order = db.session.execute(
            db.select(TripOrder).where(TripOrder.order_id == order.id)
        ).scalar_one()
        history = db.session.execute(
            db.select(OrderStatusHistory).where(OrderStatusHistory.order_id == order.id)
        ).scalar_one()
        trip = db.session.get(DeliveryTrip, trip_order.trip_id)
        assert order.customer_user_id == customer_id
        assert order.grand_total == Decimal("291.00")
        assert len(items) == 1
        assert items[0].item_name_snapshot == "Paneer Bowl"
        assert items[0].unit_price_snapshot == Decimal("125.50")
        assert items[0].quantity == 2
        assert payment.payment_method == "COD"
        assert payment.amount == Decimal("291.00")
        assert payment.payment_status == "PENDING"
        assert history.from_status is None
        assert history.to_status == "PLACED"
        assert trip.delivery_type == "EXPRESS"
        assert trip.trip_status == "CLOSED"


def test_saver_orders_join_same_restaurant_batch_within_300_meters(client, app):
    customer_id = _create_user(app)
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    first_address_id = _create_address(app, customer_id, label="Home")
    second_address_id = _create_address(
        app,
        customer_id,
        label="Nearby",
        latitude=Decimal("26.913000"),
        longitude=Decimal("75.787300"),
        is_default=False,
    )
    _login(client)

    _add_to_cart(client, restaurant_id, menu_item_id)
    first = _place_order(client, first_address_id, "SAVER")
    _add_to_cart(client, restaurant_id, menu_item_id)
    second = _place_order(client, second_address_id, "SAVER")

    assert first.status_code == 201
    assert first.json["order"]["deliveryFee"] == "20.00"
    assert second.status_code == 201
    with app.app_context():
        trips = (
            db.session.execute(
                db.select(DeliveryTrip).where(DeliveryTrip.delivery_type == "SAVER")
            )
            .scalars()
            .all()
        )
        assert len(trips) == 1
        assert trips[0].trip_status == "OPEN"
        assert trips[0].closes_at - trips[0].opened_at == timedelta(minutes=10)
        members = (
            db.session.execute(
                db.select(TripOrder).where(TripOrder.trip_id == trips[0].id)
            )
            .scalars()
            .all()
        )
        assert len(members) == 2
        assert sorted(member.drop_sequence for member in members) == [1, 2]


def test_saver_batch_closes_at_four_orders_and_fifth_starts_another(client, app):
    customer_id = _create_user(app)
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    address_ids = [
        _create_address(
            app,
            customer_id,
            label=f"Address {index}",
            latitude=Decimal("26.912400") + Decimal(index) * Decimal("0.000100"),
            is_default=index == 0,
        )
        for index in range(5)
    ]
    _login(client)

    responses = []
    for address_id in address_ids:
        _add_to_cart(client, restaurant_id, menu_item_id)
        responses.append(_place_order(client, address_id, "SAVER"))

    assert all(response.status_code == 201 for response in responses)
    with app.app_context():
        trips = (
            db.session.execute(
                db.select(DeliveryTrip)
                .where(DeliveryTrip.delivery_type == "SAVER")
                .order_by(DeliveryTrip.id)
            )
            .scalars()
            .all()
        )
        assert len(trips) == 2
        assert trips[0].trip_status == "CLOSED"
        assert trips[1].trip_status == "OPEN"
        counts = [
            db.session.execute(
                db.select(db.func.count())
                .select_from(TripOrder)
                .where(TripOrder.trip_id == trip.id)
            ).scalar_one()
            for trip in trips
        ]
        assert counts == [4, 1]


def test_cancelled_saver_member_does_not_use_batch_capacity(client, app):
    customer_id = _create_user(app)
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    address_ids = [
        _create_address(
            app,
            customer_id,
            label=f"Saver address {index}",
            latitude=Decimal("26.912400") + Decimal(index) * Decimal("0.000100"),
            is_default=index == 0,
        )
        for index in range(5)
    ]
    _login(client)
    placed = []
    for address_id in address_ids[:3]:
        _add_to_cart(client, restaurant_id, menu_item_id)
        placed.append(_place_order(client, address_id, "SAVER").json["order"]["id"])

    with app.app_context():
        cancelled_order = db.session.get(CustomerOrder, placed[0])
        cancelled_order.order_status = "CANCELLED"
        db.session.commit()

    for address_id in address_ids[3:]:
        _add_to_cart(client, restaurant_id, menu_item_id)
        assert _place_order(client, address_id, "SAVER").status_code == 201

    with app.app_context():
        trips = db.session.execute(db.select(DeliveryTrip)).scalars().all()
        assert len(trips) == 1
        assert trips[0].trip_status == "CLOSED"
        memberships = (
            db.session.execute(
                db.select(TripOrder)
                .where(TripOrder.trip_id == trips[0].id)
                .order_by(TripOrder.drop_sequence)
            )
            .scalars()
            .all()
        )
        assert [membership.drop_sequence for membership in memberships] == [
            1,
            2,
            3,
            4,
            5,
        ]
        active_count = db.session.execute(
            db.select(db.func.count())
            .select_from(TripOrder)
            .join(CustomerOrder, CustomerOrder.id == TripOrder.order_id)
            .where(
                TripOrder.trip_id == trips[0].id,
                CustomerOrder.order_status != "CANCELLED",
            )
        ).scalar_one()
        assert active_count == 4


def test_order_requires_customer_owned_address_and_available_cart(client, app):
    customer_id = _create_user(app, email="owner@example.test")
    _create_user(app, email="other@example.test")
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    owner_address_id = _create_address(app, customer_id)
    _login(client, email="other@example.test")
    _add_to_cart(client, restaurant_id, menu_item_id)

    invalid_address = _place_order(client, owner_address_id)
    assert invalid_address.status_code == 404

    _login(client, email="owner@example.test")
    _add_to_cart(client, restaurant_id, menu_item_id)
    with app.app_context():
        item = db.session.get(MenuItem, menu_item_id)
        item.is_available = False
        db.session.commit()
    unavailable = _place_order(client, owner_address_id)

    assert unavailable.status_code == 409
    assert (
        client.get("/api/customer/cart").json["cart"]["items"][0]["available"] is False
    )
    with app.app_context():
        assert db.session.execute(db.select(CustomerOrder)).scalars().all() == []
        assert db.session.execute(db.select(CustomerCart)).scalars().first() is not None
        assert (
            db.session.execute(db.select(CustomerCartItem)).scalars().first()
            is not None
        )


def test_customer_can_review_a_delivered_order_once(client, app):
    customer_id = _create_user(app)
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    address_id = _create_address(app, customer_id)
    _login(client)
    _add_to_cart(client, restaurant_id, menu_item_id)
    placed = _place_order(client, address_id)
    order_id = placed.json["order"]["id"]
    with app.app_context():
        order = db.session.get(CustomerOrder, order_id)
        order.order_status = "DELIVERED"
        db.session.commit()

    created = _post(
        client,
        f"/api/orders/{order_id}/review",
        json={"rating": 5, "comment": "  Great meal and delivery.  "},
    )
    duplicate = _post(
        client,
        f"/api/orders/{order_id}/review",
        json={"rating": 4, "comment": "A second review."},
    )
    detail = client.get(f"/api/orders/{order_id}")
    order_list = client.get("/api/orders")

    assert created.status_code == 201
    assert created.json["review"]["rating"] == 5
    assert created.json["review"]["comment"] == "Great meal and delivery."
    assert duplicate.status_code == 409
    assert detail.json["order"]["review"] == created.json["review"]
    assert order_list.json["orders"][0]["review"] == created.json["review"]
    with app.app_context():
        reviews = (
            db.session.execute(
                db.select(CustomerReview).where(CustomerReview.order_id == order_id)
            )
            .scalars()
            .all()
        )
        assert len(reviews) == 1


def test_customer_cannot_review_an_undelivered_or_another_customers_order(client, app):
    customer_id = _create_user(app, email="owner@example.test")
    _create_user(app, email="other@example.test")
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    address_id = _create_address(app, customer_id)
    _login(client, email="owner@example.test")
    _add_to_cart(client, restaurant_id, menu_item_id)
    order_id = _place_order(client, address_id).json["order"]["id"]

    undelivered = _post(
        client,
        f"/api/orders/{order_id}/review",
        json={"rating": 5},
    )
    with app.app_context():
        order = db.session.get(CustomerOrder, order_id)
        order.order_status = "DELIVERED"
        db.session.commit()
    _login(client, email="other@example.test")
    not_owned = _post(
        client,
        f"/api/orders/{order_id}/review",
        json={"rating": 5},
    )

    assert undelivered.status_code == 409
    assert not_owned.status_code == 404


@pytest.mark.parametrize("rating", [0, 6, 1.5, "5", True, None])
def test_customer_review_requires_an_integer_rating_from_one_to_five(
    client, app, rating
):
    _create_user(app)
    _login(client)

    response = _post(client, "/api/orders/1/review", json={"rating": rating})

    assert response.status_code == 400


def test_customer_review_validates_optional_comment(client, app):
    _create_user(app)
    _login(client)

    too_long = _post(
        client,
        "/api/orders/1/review",
        json={"rating": 5, "comment": "x" * 1001},
    )
    invalid_type = _post(
        client,
        "/api/orders/1/review",
        json={"rating": 5, "comment": 5},
    )
    valid_unicode_boundary = _post(
        client,
        "/api/orders/1/review",
        json={"rating": 5, "comment": "😀" * 500},
    )
    invalid_unicode_length = _post(
        client,
        "/api/orders/1/review",
        json={"rating": 5, "comment": "😀" * 501},
    )

    assert too_long.status_code == 400
    assert invalid_type.status_code == 400
    assert valid_unicode_boundary.status_code == 404
    assert invalid_unicode_length.status_code == 400


def test_non_customer_cannot_submit_customer_order_review(client, app):
    _create_user(app, role="RESTAURANT", email="restaurant@example.test")
    _login(client, role="RESTAURANT", email="restaurant@example.test")

    response = _post(client, "/api/orders/1/review", json={"rating": 5})

    assert response.status_code == 403


@pytest.mark.parametrize(
    ("payload", "status"),
    [
        ({"addressId": 1, "deliveryType": "SAVER", "paymentMethod": "ONLINE"}, 400),
        ({"addressId": 1, "deliveryType": "UNKNOWN"}, 400),
        ({"addressId": 0, "deliveryType": "EXPRESS"}, 400),
    ],
)
def test_order_rejects_unsupported_checkout_options(client, app, payload, status):
    _create_user(app)
    _login(client)

    response = _post(client, "/api/orders", json=payload)

    assert response.status_code == status


def test_cart_rejects_invalid_quantity_and_new_orders_require_nonempty_cart(
    client, app
):
    customer_id = _create_user(app)
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    address_id = _create_address(app, customer_id)
    _login(client)

    invalid = _add_to_cart(client, restaurant_id, menu_item_id, quantity=100)
    empty_order = _place_order(client, address_id)

    assert invalid.status_code == 400
    assert empty_order.status_code == 409


def test_customer_can_track_and_cancel_open_saver_order(client, app):
    customer_id = _create_user(app)
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    address_id = _create_address(app, customer_id)
    _login(client)
    _add_to_cart(client, restaurant_id, menu_item_id)
    placed = _place_order(client, address_id, "SAVER")
    order_id = placed.json["order"]["id"]

    response = client.get("/api/orders")
    assert response.status_code == 200
    assert len(response.json["orders"]) == 1
    assert response.json["orders"][0]["cancellationAllowed"] is True

    response = client.get(f"/api/orders/{order_id}")
    assert response.status_code == 200
    order_data = response.json["order"]
    assert order_data["items"][0]["name"] == "Paneer Bowl"
    assert order_data["history"][0]["status"] == "PLACED"
    assert order_data["trip"]["status"] == "OPEN"
    assert order_data["trip"]["orderCount"] == 1

    response = _post(client, f"/api/orders/{order_id}/cancel", json={})
    assert response.status_code == 200
    assert response.json["order"]["status"] == "CANCELLED"
    with app.app_context():
        order = db.session.get(CustomerOrder, order_id)
        payment = db.session.execute(
            db.select(Payment).where(Payment.order_id == order_id)
        ).scalar_one()
        trip_order = db.session.execute(
            db.select(TripOrder).where(TripOrder.order_id == order_id)
        ).scalar_one()
        trip = db.session.get(DeliveryTrip, trip_order.trip_id)
        history = (
            db.session.execute(
                db.select(OrderStatusHistory)
                .where(OrderStatusHistory.order_id == order_id)
                .order_by(OrderStatusHistory.id.desc())
            )
            .scalars()
            .first()
        )
        assert order.order_status == "CANCELLED"
        assert payment.payment_status == "CANCELLED"
        assert trip.trip_status == "CLOSED"
        assert history.to_status == "CANCELLED"


def test_customer_cannot_read_another_customers_order(client, app):
    first_customer_id = _create_user(app, email="first@example.test")
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    address_id = _create_address(app, first_customer_id)
    _login(client, email="first@example.test")
    _add_to_cart(client, restaurant_id, menu_item_id)
    order = _place_order(client, address_id)
    order_id = order.json["order"]["id"]

    _create_user(app, email="second@example.test")
    _login(client, email="second@example.test")
    response = client.get(f"/api/orders/{order_id}")

    assert response.status_code == 404


def test_saver_order_cannot_be_cancelled_after_trip_closes(client, app):
    customer_id = _create_user(app)
    restaurant_id, menu_item_id, _ = _create_restaurant(app)
    address_id = _create_address(app, customer_id)
    _login(client)
    _add_to_cart(client, restaurant_id, menu_item_id)
    order = _place_order(client, address_id, "SAVER")
    order_id = order.json["order"]["id"]
    with app.app_context():
        trip_order = db.session.execute(
            db.select(TripOrder).where(TripOrder.order_id == order_id)
        ).scalar_one()
        trip = db.session.get(DeliveryTrip, trip_order.trip_id)
        trip.trip_status = "CLOSED"
        db.session.commit()

    response = _post(client, f"/api/orders/{order_id}/cancel", json={})

    assert response.status_code == 409
    assert "trip is open" in response.json["error"]
