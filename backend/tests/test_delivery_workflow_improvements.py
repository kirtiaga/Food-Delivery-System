from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import event
from sqlalchemy.dialects import mssql
from werkzeug.security import check_password_hash, generate_password_hash

from backend.app.extensions import db
from backend.app.models import (
    City,
    CustomerCart,
    CustomerOrder,
    DeliveryTrip,
    MenuItem,
    OrderItem,
    OrderStatusHistory,
    Payment,
    RestaurantUser,
    RiderProfile,
    TripOrder,
    User,
)
from backend.app.time_utils import utc_now
from backend.app.trip_matching import close_expired_saver_trips
from backend.tests.test_ordering import (
    _add_to_cart,
    _create_address,
    _create_restaurant,
    _create_user,
    _csrf_headers,
    _login,
    _place_order,
    _post,
)

FAST_PASSWORD_HASH = generate_password_hash("correct-horse-7", method="pbkdf2:sha256:1000")


@pytest.fixture
def world(app, monkeypatch):
    # Reduce repeated password-hashing cost in this module's multi-role fixture.
    monkeypatch.setattr(
        "backend.tests.test_ordering.generate_password_hash",
        lambda password: FAST_PASSWORD_HASH,
    )
    customer = _create_user(app)
    restaurant_user = _create_user(app, role="RESTAURANT")
    rider = _create_user(app, role="RIDER")
    restaurant, item, second_item = _create_restaurant(app)
    address = _create_address(app, customer)
    with app.app_context():
        db.session.add_all(
            [
                RestaurantUser(
                    restaurant_id=restaurant, user_id=restaurant_user, staff_role="OWNER"
                ),
                RiderProfile(user_id=rider, vehicle_type="BICYCLE", is_available=True),
            ]
        )
        db.session.commit()

    clients = {}
    for role in ("CUSTOMER", "RESTAURANT", "RIDER"):
        role_client = app.test_client()
        _login(role_client, role=role)
        clients[role] = role_client

    def place(delivery_type="EXPRESS", address_id=None):
        customer_client = clients["CUSTOMER"]
        added = _add_to_cart(customer_client, restaurant, item)
        assert added.status_code == 200, added.json
        response = _place_order(customer_client, address_id or address, delivery_type)
        assert response.status_code == 201, response.json
        return response.json["order"]["id"]

    return {
        "app": app,
        "customer_id": customer,
        "rider_id": rider,
        "restaurant_id": restaurant,
        "item_id": item,
        "second_item_id": second_item,
        "address_id": address,
        "customer": clients["CUSTOMER"],
        "restaurant": clients["RESTAURANT"],
        "rider": clients["RIDER"],
        "place": place,
    }


def send(client, method, path, payload=None):
    kwargs = {"headers": _csrf_headers(client)}
    if payload is not None:
        kwargs["json"] = payload
    return client.open(path, method=method, **kwargs)


def trip_id_for(app, order_id):
    with app.app_context():
        return db.session.execute(
            db.select(TripOrder.trip_id).where(TripOrder.order_id == order_id)
        ).scalar_one()


def set_trip(app, trip_id, **values):
    with app.app_context():
        trip = db.session.get(DeliveryTrip, trip_id)
        for key, value in values.items():
            setattr(trip, key, value)
        db.session.commit()


def set_order(app, order_id, status):
    with app.app_context():
        order = db.session.get(CustomerOrder, order_id)
        order.order_status = status
        if status == "CANCELLED":
            order.cancelled_at = utc_now()
            order.cancellation_reason = "Test cancellation."
        db.session.commit()


def trip_status(app, trip_id):
    with app.app_context():
        return db.session.get(DeliveryTrip, trip_id).trip_status


def test_cancelling_assigned_express_order_releases_rider(world):
    app = world["app"]
    order_id = world["place"]()
    trip_id = trip_id_for(app, order_id)
    # A legacy trip could be assigned before the restaurant accepted the order.
    set_trip(app, trip_id, trip_status="ASSIGNED", rider_user_id=world["rider_id"])
    with app.app_context():
        db.session.get(RiderProfile, world["rider_id"]).is_available = False
        db.session.commit()

    response = send(world["customer"], "POST", f"/api/orders/{order_id}/cancel", {})
    assert response.status_code == 200
    with app.app_context():
        order = db.session.get(CustomerOrder, order_id)
        assert order.cancelled_at is not None
        assert order.cancellation_reason == "Customer cancelled the order."
        assert db.session.get(DeliveryTrip, trip_id).trip_status == "CANCELLED"

    assert world["rider"].get("/api/trips/current").json == {"trip": None}
    assert (
        send(world["rider"], "PUT", "/api/rider/availability", {"available": True}).status_code
        == 200
    )
    detail = world["customer"].get(f"/api/orders/{order_id}").json["order"]
    assert detail["trip"]["orderCount"] == 0
    assert detail["estimatedDelivery"] is None


def test_restaurant_rejection_cancels_only_trip_without_remaining_orders(world):
    app = world["app"]
    first = world["place"]("SAVER")
    second = world["place"]("SAVER")
    trip_id = trip_id_for(app, first)
    assert trip_id_for(app, second) == trip_id

    response = send(
        world["restaurant"], "PATCH", f"/api/orders/{first}/status", {"status": "CANCELLED"}
    )
    assert response.status_code == 200
    assert trip_status(app, trip_id) == "OPEN"
    remaining = world["customer"].get(f"/api/orders/{second}").json["order"]
    assert remaining["trip"]["orderCount"] == 1

    response = send(
        world["restaurant"], "PATCH", f"/api/orders/{second}/status", {"status": "CANCELLED"}
    )
    assert response.status_code == 200
    assert trip_status(app, trip_id) == "CANCELLED"
    with app.app_context():
        for order_id in (first, second):
            order = db.session.get(CustomerOrder, order_id)
            assert order.cancelled_at is not None
            assert order.cancellation_reason == "Restaurant rejected the order."
            payment = db.session.execute(
                db.select(Payment).where(Payment.order_id == order_id)
            ).scalar_one()
            assert payment.payment_status == "CANCELLED"

    response = send(world["rider"], "POST", f"/api/trips/{trip_id}/accept")
    assert response.status_code == 409


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("GET", "/api/trips/current", None),
        ("GET", "/api/rider/availability", None),
        ("POST", "accept-another", None),
    ],
)
def test_rider_requests_release_legacy_stuck_trips(world, method, path, payload):
    app = world["app"]
    stuck_order = world["place"]()
    stuck_trip = trip_id_for(app, stuck_order)
    other_order = world["place"]()
    other_trip = trip_id_for(app, other_order)
    set_trip(app, stuck_trip, trip_status="ASSIGNED", rider_user_id=world["rider_id"])
    set_order(app, stuck_order, "CANCELLED")
    set_order(app, other_order, "PREPARED")

    if path == "accept-another":
        path = f"/api/trips/{other_trip}/accept"
    response = send(world["rider"], method, path, payload)
    assert response.status_code == 200, response.json
    assert trip_status(app, stuck_trip) == "CANCELLED"


def test_legacy_trip_with_delivered_orders_is_completed(world):
    app = world["app"]
    order_id = world["place"]()
    trip_id = trip_id_for(app, order_id)
    set_trip(app, trip_id, trip_status="IN_PROGRESS", rider_user_id=world["rider_id"])
    set_order(app, order_id, "DELIVERED")

    assert world["rider"].get("/api/trips/current").json == {"trip": None}
    assert trip_status(app, trip_id) == "COMPLETED"


def test_rider_cannot_accept_legacy_trip_without_active_orders(world):
    app = world["app"]
    order_id = world["place"]()
    trip_id = trip_id_for(app, order_id)
    set_order(app, order_id, "CANCELLED")

    response = send(world["rider"], "POST", f"/api/trips/{trip_id}/accept")
    assert response.status_code == 409
    assert "no active orders" in response.json["error"]
    with app.app_context():
        assert db.session.get(DeliveryTrip, trip_id).rider_user_id is None
        assert db.session.get(RiderProfile, world["rider_id"]).is_available is True


def test_rider_acceptance_uses_sql_server_locks(world):
    app = world["app"]
    order_id = world["place"]()
    set_order(app, order_id, "PREPARED")
    trip_id = trip_id_for(app, order_id)
    compiled = []

    with app.app_context():
        engine = db.engine

        def capture(connection, clause, multiparams, params, options):
            if getattr(clause, "is_select", False):
                compiled.append(str(clause.compile(dialect=mssql.dialect())))

        event.listen(engine, "before_execute", capture)
        try:
            response = send(world["rider"], "POST", f"/api/trips/{trip_id}/accept")
        finally:
            event.remove(engine, "before_execute", capture)

    assert response.status_code == 200
    locked = [sql for sql in compiled if "WITH (UPDLOCK, HOLDLOCK)" in sql]
    assert any("RiderProfiles" in sql for sql in locked)
    assert sum("DeliveryTrips" in sql for sql in locked) >= 2

    second = world["place"]()
    set_order(app, second, "PREPARED")
    second_trip = trip_id_for(app, second)
    with app.app_context():
        db.session.get(RiderProfile, world["rider_id"]).is_available = True
        db.session.commit()
    response = send(world["rider"], "POST", f"/api/trips/{second_trip}/accept")
    assert response.status_code == 409
    assert trip_status(app, second_trip) == "CLOSED"


def test_available_rider_trips_include_restaurant_location_and_batch_queries(world):
    app = world["app"]
    set_order(app, world["place"](), "PREPARED")

    def count_queries():
        statements = []
        with app.app_context():
            engine = db.engine

            def capture(connection, cursor, statement, parameters, context, executemany):
                if statement.lstrip().upper().startswith("SELECT"):
                    statements.append(statement)

            event.listen(engine, "before_cursor_execute", capture)
            try:
                response = world["rider"].get("/api/trips/available")
            finally:
                event.remove(engine, "before_cursor_execute", capture)
        assert response.status_code == 200
        return response.json["trips"], len(statements)

    trips, single_count = count_queries()
    assert len(trips) == 1
    assert trips[0]["restaurant"] == "Curry Corner"
    assert trips[0]["restaurantAddress"] == "1 Curry Corner Road"
    assert trips[0]["restaurantCity"] == "Jaipur"

    set_order(app, world["place"](), "PREPARED")
    set_order(app, world["place"](), "PREPARED")
    trips, multiple_count = count_queries()
    assert len(trips) == 3
    assert multiple_count == single_count


def create_other_city_address(world):
    app = world["app"]
    with app.app_context():
        city = City(name="Pune", state_province="Maharashtra", country_code="IN", is_active=True)
        db.session.add(city)
        db.session.commit()
    return _create_address(
        app, world["customer_id"], label="Other city", city_name="Pune", is_default=False
    )


def test_checkout_and_preview_reject_address_in_another_city(world):
    customer = world["customer"]
    other_address = create_other_city_address(world)
    _add_to_cart(customer, world["restaurant_id"], world["item_id"])

    checkout = _place_order(customer, other_address)
    preview = _post(customer, "/api/batches/check", json={"addressId": other_address})
    for response in (checkout, preview):
        assert response.status_code == 409
        assert "Jaipur" in response.json["error"]
    with world["app"].app_context():
        assert db.session.execute(db.select(CustomerOrder)).scalars().all() == []
        assert db.session.execute(db.select(CustomerCart)).scalar_one() is not None


def test_checkout_rejects_total_above_database_limit(world):
    app = world["app"]
    customer = world["customer"]
    _add_to_cart(customer, world["restaurant_id"], world["item_id"], quantity=99)
    _add_to_cart(customer, world["restaurant_id"], world["item_id"])
    with app.app_context():
        db.session.get(MenuItem, world["item_id"]).current_price = Decimal("99999999.99")
        db.session.get(MenuItem, world["second_item_id"]).is_available = True
        db.session.commit()

    # 100 items exceed the limit; add a second item to make the overflow independent
    # of the cart's per-item quantity limit.
    _add_to_cart(customer, world["restaurant_id"], world["second_item_id"], quantity=99)
    with app.app_context():
        db.session.get(MenuItem, world["second_item_id"]).current_price = Decimal("99999999.99")
        db.session.commit()

    response = _place_order(customer, world["address_id"])
    assert response.status_code == 400
    assert "9999999999.99" in response.json["error"]
    with app.app_context():
        assert db.session.execute(db.select(CustomerOrder)).scalars().all() == []


def test_checkout_accepts_maximum_total_and_rejects_delivery_fee_overflow(world):
    app = world["app"]
    customer = world["customer"]
    with app.app_context():
        db.session.get(MenuItem, world["item_id"]).current_price = Decimal("99999999.99")
        second = db.session.get(MenuItem, world["second_item_id"])
        second.is_available = True
        second.current_price = Decimal("99999960.99")
        db.session.commit()
    assert (
        _add_to_cart(customer, world["restaurant_id"], world["item_id"], quantity=99).status_code
        == 200
    )
    assert (
        _add_to_cart(customer, world["restaurant_id"], world["second_item_id"]).status_code == 200
    )

    overflow = _place_order(customer, world["address_id"], "EXPRESS")
    assert overflow.status_code == 400

    with app.app_context():
        db.session.get(MenuItem, world["second_item_id"]).current_price = Decimal("99999960.98")
        db.session.commit()
    response = _place_order(customer, world["address_id"], "EXPRESS")
    assert response.status_code == 201, response.json
    assert response.json["order"]["grandTotal"] == "9999999999.99"


@pytest.mark.parametrize("expected", ["165.50", 165.5])
def test_checkout_accepts_matching_expected_total(world, expected):
    customer = world["customer"]
    _add_to_cart(customer, world["restaurant_id"], world["item_id"])
    response = _post(
        customer,
        "/api/orders",
        json={
            "addressId": world["address_id"],
            "deliveryType": "EXPRESS",
            "expectedTotal": expected,
        },
    )
    assert response.status_code == 201
    assert response.json["order"]["grandTotal"] == "165.50"
    assert set(response.json["order"]["estimatedDelivery"]) == {"from", "to"}


def test_checkout_rejects_changed_price_and_preserves_cart(world):
    app = world["app"]
    customer = world["customer"]
    _add_to_cart(customer, world["restaurant_id"], world["item_id"])
    with app.app_context():
        db.session.get(MenuItem, world["item_id"]).current_price = Decimal("130.00")
        db.session.commit()

    response = _post(
        customer,
        "/api/orders",
        json={
            "addressId": world["address_id"],
            "deliveryType": "EXPRESS",
            "expectedTotal": "165.50",
        },
    )
    assert response.status_code == 409
    assert "Prices have changed" in response.json["error"]
    with app.app_context():
        assert db.session.execute(db.select(CustomerOrder)).scalars().all() == []
        assert db.session.execute(db.select(CustomerCart)).scalar_one() is not None


@pytest.mark.parametrize("expected", [None, True, "", "abc", "NaN", "Infinity", -1, [], {}])
def test_checkout_rejects_invalid_expected_total(world, expected):
    response = _post(
        world["customer"],
        "/api/orders",
        json={
            "addressId": world["address_id"],
            "deliveryType": "EXPRESS",
            "expectedTotal": expected,
        },
    )
    assert response.status_code == 400


def test_checkout_closes_only_current_restaurants_expired_trips(world):
    app = world["app"]
    own_order = world["place"]("SAVER")
    own_trip = trip_id_for(app, own_order)
    other_restaurant, _, _ = _create_restaurant(app, name="Other Restaurant")
    with app.app_context():
        now = utc_now()
        other = DeliveryTrip(
            restaurant_id=other_restaurant,
            delivery_type="SAVER",
            trip_status="OPEN",
            opened_at=now - timedelta(minutes=11),
            closes_at=now - timedelta(minutes=1),
        )
        db.session.add(other)
        db.session.commit()
        other_trip = other.id
    set_trip(
        app,
        own_trip,
        opened_at=utc_now() - timedelta(minutes=11),
        closes_at=utc_now() - timedelta(minutes=1),
    )

    world["place"]("SAVER")
    assert trip_status(app, own_trip) == "CLOSED"
    assert trip_status(app, other_trip) == "OPEN"
    with app.app_context():
        assert close_expired_saver_trips() == 1
        db.session.commit()
    assert trip_status(app, other_trip) == "CLOSED"


def test_batch_preview_is_read_only_and_matches_checkout(world):
    app = world["app"]
    customer = world["customer"]
    _add_to_cart(customer, world["restaurant_id"], world["item_id"])

    initial = _post(customer, "/api/batches/check", json={"addressId": world["address_id"]})
    assert initial.status_code == 200
    assert initial.json == {
        "saver": {"willJoinBatch": False, "orderCount": 0, "closesAt": None},
        "estimates": {
            "EXPRESS": {"minMinutes": 30, "maxMinutes": 45},
            "SAVER": {"minMinutes": 30, "maxMinutes": 55},
        },
        "deliveryFees": {"EXPRESS": "40.00", "SAVER": "20.00"},
    }
    with app.app_context():
        assert db.session.execute(db.select(DeliveryTrip)).scalars().all() == []
        assert db.session.execute(db.select(CustomerOrder)).scalars().all() == []

    first = _place_order(customer, world["address_id"], "SAVER").json["order"]["id"]
    trip_id = trip_id_for(app, first)
    _add_to_cart(customer, world["restaurant_id"], world["item_id"])
    preview = _post(customer, "/api/batches/check", json={"addressId": world["address_id"]})
    with app.app_context():
        closes_at = db.session.get(DeliveryTrip, trip_id).closes_at
    assert preview.json["saver"] == {
        "willJoinBatch": True,
        "orderCount": 1,
        "closesAt": closes_at.isoformat() + "Z",
    }

    set_trip(
        app,
        trip_id,
        opened_at=utc_now() - timedelta(minutes=11),
        closes_at=utc_now() - timedelta(seconds=1),
    )
    expired = _post(customer, "/api/batches/check", json={"addressId": world["address_id"]})
    assert expired.json["saver"]["willJoinBatch"] is False
    assert trip_status(app, trip_id) == "OPEN"


def test_batch_preview_validates_access_and_address(world):
    app = world["app"]
    customer = world["customer"]
    assert _post(customer, "/api/batches/check", json={}).status_code == 400
    assert _post(customer, "/api/batches/check", json={"addressId": 99999}).status_code == 404
    assert (
        _post(customer, "/api/batches/check", json={"addressId": world["address_id"]}).status_code
        == 409
    )
    assert (
        _post(
            world["restaurant"],
            "/api/batches/check",
            json={"addressId": world["address_id"]},
        ).status_code
        == 403
    )
    assert app.test_client().post("/api/batches/check", json={}).status_code == 401

    other = _create_user(app, email="other-customer@example.test")
    other_address = _create_address(app, other, is_default=False)
    assert (
        _post(customer, "/api/batches/check", json={"addressId": other_address}).status_code == 404
    )


@pytest.mark.parametrize(("delivery_type", "maximum"), [("EXPRESS", 45), ("SAVER", 55)])
def test_server_returns_delivery_estimates(world, delivery_type, maximum):
    app = world["app"]
    customer = world["customer"]
    cart = customer.get("/api/customer/cart").json
    assert cart["configuration"]["deliveryEstimates"][delivery_type] == {
        "minMinutes": 30,
        "maxMinutes": maximum,
    }
    order_id = world["place"](delivery_type)
    detail = customer.get(f"/api/orders/{order_id}").json["order"]
    with app.app_context():
        placed = db.session.get(CustomerOrder, order_id).placed_at
    assert detail["estimatedDelivery"] == {
        "from": (placed + timedelta(minutes=30)).isoformat() + "Z",
        "to": (placed + timedelta(minutes=maximum)).isoformat() + "Z",
    }
    set_order(app, order_id, "DELIVERED")
    assert customer.get(f"/api/orders/{order_id}").json["order"]["estimatedDelivery"] is None


def clone_orders(world, source_id, count):
    app = world["app"]
    with app.app_context():
        source = db.session.get(CustomerOrder, source_id)
        for index in range(count):
            values = {
                attribute.key: getattr(source, attribute.key)
                for attribute in CustomerOrder.__mapper__.column_attrs
                if attribute.key not in {"id", "grand_total"}
            }
            values["order_number"] = f"CLONE-{source_id}-{index}"
            values["placed_at"] = source.placed_at + timedelta(seconds=index + 1)
            db.session.add(CustomerOrder(**values))
        db.session.commit()


def test_customer_orders_pagination(world):
    customer = world["customer"]
    ids = [world["place"]() for _ in range(3)]
    base = datetime(2026, 1, 1)
    with world["app"].app_context():
        for index, order_id in enumerate(ids):
            db.session.get(CustomerOrder, order_id).placed_at = base + timedelta(minutes=index)
        db.session.commit()

    default = customer.get("/api/orders").json
    assert [order["id"] for order in default["orders"]] == list(reversed(ids))
    assert default["pagination"] == {"limit": 100, "offset": 0, "hasMore": False}

    first = customer.get("/api/orders?limit=2&offset=0").json
    assert [order["id"] for order in first["orders"]] == [ids[2], ids[1]]
    assert first["pagination"] == {"limit": 2, "offset": 0, "hasMore": True}

    second = customer.get("/api/orders?limit=2&offset=2").json
    assert [order["id"] for order in second["orders"]] == [ids[0]]
    assert second["pagination"]["hasMore"] is False

    offset_only = customer.get("/api/orders?offset=1").json
    assert offset_only["pagination"] == {"limit": 20, "offset": 1, "hasMore": False}
    assert len(offset_only["orders"]) == 2

    clone_orders(world, ids[0], 100)
    capped = customer.get("/api/orders").json
    assert len(capped["orders"]) == 100
    assert capped["pagination"] == {"limit": 100, "offset": 0, "hasMore": True}


@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=101",
        "limit=-1",
        "limit=abc",
        "limit=",
        "limit=1.5",
        "offset=-1",
        "offset=abc",
        "offset=",
        "offset=99999999999999999999",
        "limit=1&limit=2",
    ],
)
def test_customer_orders_reject_invalid_pagination(world, query):
    assert world["customer"].get(f"/api/orders?{query}").status_code == 400


@pytest.mark.parametrize("prefix", ["/api/restaurant/menu-items", "/api/menu-items"])
def test_restaurant_updates_subset_of_menu_fields(world, prefix):
    app = world["app"]
    restaurant = world["restaurant"]
    path = f"{prefix}/{world['item_id']}"

    response = send(restaurant, "PUT", path, {"price": "140.00"})
    assert response.status_code == 200
    assert response.json["item"] == {
        "id": world["item_id"],
        "name": "Paneer Bowl",
        "price": "140.00",
    }

    response = send(
        restaurant,
        "PUT",
        path,
        {"name": "  Spicy Paneer  ", "description": None, "available": False},
    )
    assert response.status_code == 200
    with app.app_context():
        item = db.session.get(MenuItem, world["item_id"])
        assert item.name == "Spicy Paneer"
        assert item.description is None
        assert item.is_available is False
        assert item.current_price == Decimal("140.00")

    assert send(restaurant, "PUT", path, {"name": "SPICY PANEER"}).status_code == 200
    duplicate = send(restaurant, "PUT", path, {"name": "sold out dosa", "price": "1.00"})
    assert duplicate.status_code == 409
    with app.app_context():
        item = db.session.get(MenuItem, world["item_id"])
        assert item.name == "SPICY PANEER"
        assert item.current_price == Decimal("140.00")


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"price": "-1"},
        {"name": " "},
        {"name": "x" * 151},
        {"name": 3},
        {"description": "x" * 501},
        {"description": 4},
        {"available": "false"},
        {"restaurantId": 2},
    ],
)
def test_restaurant_rejects_invalid_menu_updates(world, payload):
    response = send(
        world["restaurant"],
        "PUT",
        f"/api/restaurant/menu-items/{world['item_id']}",
        payload,
    )
    assert response.status_code == 400


def test_restaurant_soft_deletes_menu_item_and_preserves_order_history(world):
    app = world["app"]
    order_id = world["place"]()
    customer = world["customer"]
    _add_to_cart(customer, world["restaurant_id"], world["item_id"])
    path = f"/api/restaurant/menu-items/{world['item_id']}"

    assert send(customer, "DELETE", path).status_code == 403
    assert send(world["restaurant"], "DELETE", path).status_code == 200
    with app.app_context():
        assert db.session.get(MenuItem, world["item_id"]).is_active is False
        item = db.session.execute(
            db.select(OrderItem).where(OrderItem.order_id == order_id)
        ).scalar_one()
        assert item.item_name_snapshot == "Paneer Bowl"

    menu = world["restaurant"].get("/api/restaurant/menu").json["restaurants"][0]["items"]
    assert world["item_id"] not in [item["id"] for item in menu]
    assert _place_order(customer, world["address_id"]).status_code == 409
    assert send(world["restaurant"], "DELETE", path).status_code == 404
    assert send(world["restaurant"], "PUT", path, {"price": "10"}).status_code == 404


def test_restaurant_cannot_change_unowned_menu_items(world):
    app = world["app"]
    _, other_item, _ = _create_restaurant(app, name="Unowned", city_name="Udaipur")
    restaurant = world["restaurant"]
    assert (
        send(restaurant, "PUT", f"/api/menu-items/{other_item}", {"available": False}).status_code
        == 404
    )
    assert send(restaurant, "DELETE", f"/api/restaurant/menu-items/{other_item}").status_code == 404
    with app.app_context():
        assert db.session.get(MenuItem, other_item).is_active is True


def test_restaurant_bulk_transition_is_atomic(world):
    app = world["app"]
    restaurant = world["restaurant"]
    first = world["place"]("SAVER")
    second = world["place"]("SAVER")
    cancelled = world["place"]("SAVER")
    trip_id = trip_id_for(app, first)
    set_order(app, cancelled, "CANCELLED")
    path = f"/api/restaurant/trips/{trip_id}/status"

    listed = restaurant.get("/api/restaurant/orders").json["orders"]
    assert {order["id"] for order in listed} == {first, second}
    trip = listed[0]["trip"]
    assert set(trip) == {"id", "status", "deliveryType", "closesAt", "orderCount"}
    assert trip["id"] == trip_id
    assert trip["orderCount"] == 2

    set_order(app, second, "ACCEPTED")
    conflict = send(restaurant, "PATCH", path, {"status": "ACCEPTED"})
    assert conflict.status_code == 409
    with app.app_context():
        assert db.session.get(CustomerOrder, first).order_status == "PLACED"
        assert db.session.get(CustomerOrder, second).order_status == "ACCEPTED"

    set_order(app, second, "PLACED")
    accepted = send(restaurant, "PATCH", path, {"status": "ACCEPTED"})
    assert accepted.status_code == 200
    preparing = send(restaurant, "PATCH", path, {"status": "PREPARING"})
    assert preparing.status_code == 200
    with app.app_context():
        assert db.session.get(CustomerOrder, first).order_status == "PREPARING"
        assert db.session.get(CustomerOrder, second).order_status == "PREPARING"
        assert db.session.get(CustomerOrder, cancelled).order_status == "CANCELLED"
        history = (
            db.session.execute(
                db.select(OrderStatusHistory.to_status)
                .where(OrderStatusHistory.order_id == first)
                .order_by(OrderStatusHistory.id)
            )
            .scalars()
            .all()
        )
        assert history == ["PLACED", "ACCEPTED", "PREPARING"]

    for payload in ({}, {"status": "CANCELLED"}, {"status": []}):
        assert send(restaurant, "PATCH", path, payload).status_code == 400
    assert send(world["customer"], "PATCH", path, {"status": "PREPARING"}).status_code == 403
    assert (
        send(
            restaurant,
            "PATCH",
            "/api/restaurant/trips/99999/status",
            {"status": "ACCEPTED"},
        ).status_code
        == 404
    )


def test_restaurant_cannot_update_unowned_or_empty_trip(world):
    app = world["app"]
    order_id = world["place"]()
    trip_id = trip_id_for(app, order_id)
    other_user = _create_user(app, role="RESTAURANT", email="other-restaurant@example.test")
    assert other_user
    other = app.test_client()
    _login(other, role="RESTAURANT", email="other-restaurant@example.test")
    path = f"/api/restaurant/trips/{trip_id}/status"
    assert send(other, "PATCH", path, {"status": "ACCEPTED"}).status_code == 404

    set_order(app, order_id, "CANCELLED")
    assert send(world["restaurant"], "PATCH", path, {"status": "ACCEPTED"}).status_code == 409

    out_order = world["place"]()
    set_order(app, out_order, "OUT_FOR_DELIVERY")
    response = send(
        world["restaurant"],
        "PATCH",
        f"/api/orders/{out_order}/status",
        {"status": "ACCEPTED"},
    )
    assert response.status_code == 409


def test_restaurant_order_history(world):
    app = world["app"]
    active = world["place"]()
    delivered = world["place"]()
    travelling = world["place"]()
    cancelled = world["place"]()
    set_order(app, delivered, "DELIVERED")
    set_order(app, travelling, "OUT_FOR_DELIVERY")
    set_order(app, cancelled, "CANCELLED")

    other_restaurant, _, _ = _create_restaurant(app, name="Unowned", city_name="Udaipur")
    with app.app_context():
        # Move no existing order; create a separate order for the unowned restaurant.
        source = db.session.get(CustomerOrder, delivered)
        foreign = CustomerOrder(
            order_number="FOREIGN-ORDER",
            customer_user_id=source.customer_user_id,
            restaurant_id=other_restaurant,
            delivery_type="EXPRESS",
            order_status="DELIVERED",
            subtotal_amount=Decimal("10.00"),
            delivery_fee=Decimal("40.00"),
            delivery_address_snapshot="Foreign address",
            delivery_city_snapshot="Udaipur",
            delivery_latitude=Decimal("24.000000"),
            delivery_longitude=Decimal("73.000000"),
        )
        db.session.add(foreign)
        db.session.commit()

    response = world["restaurant"].get("/api/restaurant/orders/history")
    assert response.status_code == 200
    orders = response.json["orders"]
    assert [order["id"] for order in orders] == [cancelled, travelling, delivered]
    assert active not in [order["id"] for order in orders]
    assert world["customer"].get("/api/restaurant/orders/history").status_code == 403

    clone_orders(world, delivered, 50)
    limited = world["restaurant"].get("/api/restaurant/orders/history").json["orders"]
    assert len(limited) == 50


def test_rider_trip_history_returns_only_own_completed_trips(world):
    app = world["app"]
    rider = world["rider_id"]
    other_rider = _create_user(app, role="RIDER", email="other-rider@example.test")
    trips = [trip_id_for(app, world["place"]()) for _ in range(53)]
    now = utc_now()
    with app.app_context():
        db.session.add(RiderProfile(user_id=other_rider, vehicle_type="SCOOTER"))
        db.session.flush()
        for index, trip_id in enumerate(trips[:51]):
            trip = db.session.get(DeliveryTrip, trip_id)
            trip.trip_status = "COMPLETED"
            trip.rider_user_id = rider
            trip.completed_at = now + timedelta(minutes=index)
        foreign = db.session.get(DeliveryTrip, trips[51])
        foreign.trip_status = "COMPLETED"
        foreign.rider_user_id = other_rider
        cancelled = db.session.get(DeliveryTrip, trips[52])
        cancelled.trip_status = "CANCELLED"
        cancelled.rider_user_id = rider
        db.session.commit()

    response = world["rider"].get("/api/rider/trips/history")
    assert response.status_code == 200
    history = response.json["trips"]
    assert [trip["id"] for trip in history] == list(reversed(trips[1:51]))
    assert history[0]["restaurantCity"] == "Jaipur"
    assert world["customer"].get("/api/rider/trips/history").status_code == 403


def test_catalog_search_matches_restaurants_and_active_menu_items(world):
    app = world["app"]
    customer = world["customer"]
    other, other_item, _ = _create_restaurant(app, name="100% Pizza_House", city_name="Udaipur")
    with app.app_context():
        db.session.get(MenuItem, other_item).name = "Hidden Special"
        db.session.get(MenuItem, other_item).is_active = False
        db.session.commit()

    def search(q, **params):
        response = customer.get("/api/restaurants", query_string={"q": q, **params})
        assert response.status_code == 200, response.json
        return {restaurant["id"] for restaurant in response.json["restaurants"]}

    assert search("CURRY") == {world["restaurant_id"]}
    assert search("paneer") == {world["restaurant_id"]}
    assert search("hidden special") == set()
    assert search("%") == {other}
    assert search("_") == {other}
    assert search("[") == set()
    assert search("!") == set()
    assert search("") == {world["restaurant_id"], other}
    assert search("pizza", city="Jaipur") == set()
    assert customer.get("/api/restaurants", query_string={"q": "a" * 100}).status_code == 200
    assert customer.get("/api/restaurants", query_string={"q": "a" * 101}).status_code == 400


@pytest.mark.parametrize("role", ["RIDER", "RESTAURANT"])
def test_rejected_applicant_must_supply_existing_password(client, app, role):
    payload = {
        "fullName": "Original Applicant",
        "email": "applicant@example.com",
        "password": "correct-horse-7",
        "phone": "+15551234567",
        "role": role,
        "vehicleType": "SCOOTER",
        "restaurantName": "Original Restaurant",
        "addressText": "1 Original Road",
        "city": "Jaipur",
        "stateProvince": "Rajasthan",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 202
    with app.app_context():
        user = db.session.execute(
            db.select(User).where(User.email == payload["email"])
        ).scalar_one()
        user.approval_status = "REJECTED"
        db.session.commit()
        user_id = user.id

    rejected = client.post(
        "/api/auth/register",
        json={**payload, "password": "different-password-8", "fullName": "Intruder"},
    )
    assert rejected.status_code == 409
    assert rejected.json == {"error": "An account with that email or phone already exists."}
    with app.app_context():
        user = db.session.get(User, user_id)
        assert user.full_name == "Original Applicant"
        assert user.approval_status == "REJECTED"
        assert check_password_hash(user.password_hash, "correct-horse-7")

    accepted = client.post("/api/auth/register", json={**payload, "fullName": "Updated Applicant"})
    assert accepted.status_code == 202
    with app.app_context():
        assert db.session.get(User, user_id).approval_status == "PENDING"


def test_security_headers_on_success_and_error_responses(client):
    for response in (
        client.get("/api/orders"),
        client.get("/api/does-not-exist"),
        client.post("/api/auth/login", json={}),
    ):
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
