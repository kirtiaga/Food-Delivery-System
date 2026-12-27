from datetime import UTC, datetime, timedelta
from decimal import Decimal

from werkzeug.security import generate_password_hash

from backend.app.extensions import db
from backend.app.models import (
    City,
    CustomerOrder,
    DeliveryTrip,
    OrderStatusHistory,
    Payment,
    Restaurant,
    RiderProfile,
    TripOrder,
    User,
)


def _setup_trip(app, *, order_status="PREPARED"):
    with app.app_context():
        rider = User(
            full_name="Rider User",
            email="rider@example.test",
            password_hash=generate_password_hash("correct-horse-7"),
            role="RIDER",
            approval_status="APPROVED",
            is_active=True,
        )
        city = City(name="Jaipur", state_province="Rajasthan", country_code="IN", is_active=True)
        db.session.add_all([rider, city])
        db.session.flush()
        db.session.add(RiderProfile(user_id=rider.id, vehicle_type="MOTORCYCLE"))
        restaurant = Restaurant(
            city_id=city.id,
            name="Curry Corner",
            address_text="1 Restaurant Road",
            is_active=True,
        )
        db.session.add(restaurant)
        db.session.flush()
        now = datetime.now(UTC).replace(tzinfo=None)
        trip = DeliveryTrip(
            restaurant_id=restaurant.id,
            delivery_type="SAVER",
            trip_status="CLOSED",
            anchor_latitude=Decimal("26.912400"),
            anchor_longitude=Decimal("75.787300"),
            opened_at=now - timedelta(minutes=10),
            closes_at=now,
            closed_at=now,
        )
        db.session.add(trip)
        db.session.flush()

        orders = []
        for index, latitude in enumerate(("26.915000", "26.912400"), start=1):
            customer = User(
                full_name=f"Customer {index}",
                email=f"customer-{index}@example.test",
                password_hash=generate_password_hash("correct-horse-7"),
                role="CUSTOMER",
                approval_status="APPROVED",
                is_active=True,
            )
            db.session.add(customer)
            db.session.flush()
            order = CustomerOrder(
                order_number=f"TRIP-ORDER-{index}",
                customer_user_id=customer.id,
                restaurant_id=restaurant.id,
                delivery_type="SAVER",
                order_status=order_status,
                subtotal_amount=Decimal("100.00"),
                delivery_fee=Decimal("20.00"),
                tax_amount=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
                delivery_address_snapshot=f"{index} Delivery Road",
                delivery_city_snapshot="Jaipur",
                delivery_latitude=Decimal(latitude),
                delivery_longitude=Decimal("75.787300"),
            )
            db.session.add(order)
            db.session.flush()
            db.session.add_all(
                [
                    TripOrder(
                        trip_id=trip.id,
                        order_id=order.id,
                        restaurant_id=restaurant.id,
                        delivery_type="SAVER",
                        drop_sequence=index,
                    ),
                    Payment(
                        order_id=order.id,
                        payment_method="COD",
                        payment_status="PENDING",
                        amount=Decimal("120.00"),
                        currency_code="INR",
                    ),
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status="ACCEPTED",
                        to_status=order_status,
                    ),
                ]
            )
            orders.append(order.id)
        db.session.commit()
        return rider.id, trip.id, orders


def _login(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "rider@example.test", "password": "correct-horse-7"},
    )
    assert response.status_code == 200


def _csrf_headers(client):
    cookie = client.get_cookie("csrf_access_token")
    return {"X-CSRF-TOKEN": cookie.value} if cookie is not None else {}


def test_rider_accepts_trip_picks_up_and_delivers_nearest_first(client, app):
    rider_id, trip_id, order_ids = _setup_trip(app)
    _login(client)
    assert client.get("/api/trips/available").json == {"trips": []}

    response = client.put(
        "/api/rider/availability", json={"available": True}, headers=_csrf_headers(client)
    )
    assert response.status_code == 200
    available = client.get("/api/trips/available").json["trips"]
    assert [order["id"] for order in available[0]["orders"]] == [order_ids[1], order_ids[0]]

    response = client.post(f"/api/trips/{trip_id}/accept", headers=_csrf_headers(client))
    assert response.status_code == 200
    assert response.json["trip"]["status"] == "ASSIGNED"
    assert client.get("/api/trips/current").json["trip"]["id"] == trip_id

    response = client.post(f"/api/trips/{trip_id}/pickup", headers=_csrf_headers(client))
    assert response.status_code == 200
    assert response.json["trip"]["status"] == "IN_PROGRESS"
    response = client.post(
        f"/api/trips/{trip_id}/deliver",
        json={"orderId": order_ids[0]},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 409
    response = client.post(
        f"/api/trips/{trip_id}/deliver",
        json={"orderId": order_ids[1]},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 200
    response = client.post(
        f"/api/trips/{trip_id}/deliver",
        json={"orderId": order_ids[0]},
        headers=_csrf_headers(client),
    )
    assert response.status_code == 200
    assert response.json["trip"]["status"] == "COMPLETED"

    with app.app_context():
        assert db.session.get(DeliveryTrip, trip_id).rider_user_id == rider_id
        payments = (
            db.session.execute(db.select(Payment).where(Payment.order_id.in_(order_ids)))
            .scalars()
            .all()
        )
        assert all(payment.payment_status == "PAID" and payment.paid_at for payment in payments)


def test_rider_pickup_waits_until_all_active_orders_are_prepared(client, app):
    rider_id, trip_id, _ = _setup_trip(app, order_status="PREPARING")
    with app.app_context():
        # Preserve pickup restrictions for trips assigned before the prepared status existed.
        trip = db.session.get(DeliveryTrip, trip_id)
        trip.trip_status = "ASSIGNED"
        trip.rider_user_id = rider_id
        db.session.commit()
    _login(client)

    response = client.post(f"/api/trips/{trip_id}/pickup", headers=_csrf_headers(client))

    assert response.status_code == 409
    assert "must be prepared" in response.json["error"]


def test_rider_poll_closes_expired_saver_trip_for_dispatch(client, app):
    rider_id, trip_id, _ = _setup_trip(app)
    with app.app_context():
        db.session.get(RiderProfile, rider_id).is_available = True
        trip = db.session.get(DeliveryTrip, trip_id)
        trip.trip_status = "OPEN"
        trip.closed_at = None
        trip.closes_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=1)
        db.session.commit()
    _login(client)

    response = client.get("/api/trips/available")

    assert response.status_code == 200
    assert response.json["trips"][0]["id"] == trip_id
    with app.app_context():
        trip = db.session.get(DeliveryTrip, trip_id)
        assert trip.trip_status == "CLOSED"
        assert trip.closed_at is not None
