import pytest

from backend.app.extensions import db
from backend.app.models import CustomerOrder, DeliveryTrip, Payment
from backend.tests.test_delivery_workflow_improvements import send, set_order, trip_id_for
from backend.tests.test_delivery_workflow_improvements import world as world


def change(world, order_id, status, role="restaurant"):
    return send(world[role], "PATCH", f"/api/orders/{order_id}/status", {"status": status})


def available_ids(world):
    response = world["rider"].get("/api/trips/available")
    assert response.status_code == 200
    return [trip["id"] for trip in response.json["trips"]]


def test_rider_sees_order_only_after_restaurant_marks_it_prepared(world):
    app = world["app"]
    order_id = world["place"]()
    trip_id = trip_id_for(app, order_id)

    assert change(world, order_id, "PREPARED").status_code == 409
    for status in ("PLACED", "ACCEPTED", "PREPARING"):
        if status != "PLACED":
            assert change(world, order_id, status).status_code == 200
        assert available_ids(world) == []
        response = send(world["rider"], "POST", f"/api/trips/{trip_id}/accept")
        assert response.status_code == 409
        assert "must prepare" in response.json["error"]

    assert change(world, order_id, "PREPARED", role="customer").status_code == 403
    assert change(world, order_id, "PREPARED", role="rider").status_code == 403

    response = change(world, order_id, "PREPARED")
    assert response.status_code == 200
    assert response.json["order"]["status"] == "PREPARED"
    assert change(world, order_id, "PREPARED").status_code == 409
    assert change(world, order_id, "PREPARING").status_code == 409

    restaurant_orders = world["restaurant"].get("/api/restaurant/orders").json["orders"]
    assert [(order["id"], order["status"]) for order in restaurant_orders] == [
        (order_id, "PREPARED")
    ]
    customer_order = world["customer"].get(f"/api/orders/{order_id}").json["order"]
    assert customer_order["status"] == "PREPARED"
    assert [entry["status"] for entry in customer_order["history"]] == [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "PREPARED",
    ]
    notifications = world["customer"].get("/api/notifications").json["notifications"]
    assert any("has been prepared" in item["message"] for item in notifications)

    assert available_ids(world) == [trip_id]
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/accept").status_code == 200
    assert change(world, order_id, "PREPARING").status_code == 409
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/pickup").status_code == 200
    assert change(world, order_id, "PREPARED").status_code == 409


@pytest.mark.parametrize("remaining_action", ["PREPARED", "CANCELLED"])
def test_saver_trip_waits_for_every_active_order(world, remaining_action):
    app = world["app"]
    first = world["place"]("SAVER")
    second = world["place"]("SAVER")
    trip_id = trip_id_for(app, first)
    assert trip_id_for(app, second) == trip_id
    with app.app_context():
        trip = db.session.get(DeliveryTrip, trip_id)
        trip.trip_status = "CLOSED"
        trip.closed_at = trip.opened_at
        db.session.commit()

    for status in ("ACCEPTED", "PREPARING", "PREPARED"):
        assert change(world, first, status).status_code == 200
    assert available_ids(world) == []
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/accept").status_code == 409

    if remaining_action == "CANCELLED":
        assert change(world, second, "CANCELLED").status_code == 200
    else:
        for status in ("ACCEPTED", "PREPARING", "PREPARED"):
            assert change(world, second, status).status_code == 200

    assert available_ids(world) == [trip_id]
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/accept").status_code == 200
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/pickup").status_code == 200


def test_unpaid_online_order_cannot_be_marked_prepared(world):
    app = world["app"]
    order_id = world["place"]()
    trip_id = trip_id_for(app, order_id)
    set_order(app, order_id, "PREPARING")
    with app.app_context():
        payment = db.session.execute(
            db.select(Payment).where(Payment.order_id == order_id)
        ).scalar_one()
        payment.payment_method = "ONLINE"
        payment.payment_status = "PENDING"
        db.session.commit()

    assert change(world, order_id, "PREPARED").status_code == 409
    batch = send(
        world["restaurant"],
        "PATCH",
        f"/api/restaurant/trips/{trip_id}/status",
        {"status": "PREPARED"},
    )
    assert batch.status_code == 409
    with app.app_context():
        assert db.session.get(CustomerOrder, order_id).order_status == "PREPARING"
