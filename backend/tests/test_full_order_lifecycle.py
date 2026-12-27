import pytest

from backend.app.extensions import db
from backend.app.models import DeliveryTrip
from backend.app.time_utils import utc_now
from backend.tests.test_delivery_workflow_improvements import send, trip_id_for
from backend.tests.test_delivery_workflow_improvements import world as world


@pytest.mark.parametrize("delivery_type", ["EXPRESS", "SAVER"])
def test_order_lifecycle_from_customer_checkout_to_review(world, delivery_type):
    app = world["app"]
    customer = world["customer"]
    restaurant = world["restaurant"]
    rider = world["rider"]

    order_ids = [world["place"](delivery_type)]
    if delivery_type == "SAVER":
        order_ids.append(world["place"](delivery_type))
    trip_id = trip_id_for(app, order_ids[0])
    assert all(trip_id_for(app, order_id) == trip_id for order_id in order_ids)

    for status in ("ACCEPTED", "PREPARING", "PREPARED"):
        response = send(
            restaurant, "PATCH", f"/api/restaurant/trips/{trip_id}/status", {"status": status}
        )
        assert response.status_code == 200, response.json

    if delivery_type == "SAVER":
        assert rider.get("/api/trips/available").json["trips"] == []
        with app.app_context():
            trip = db.session.get(DeliveryTrip, trip_id)
            trip.closes_at = utc_now()
            db.session.commit()
        result = app.test_cli_runner().invoke(args=["close-expired-saver-trips"])
        assert result.exit_code == 0, result.output

    available = rider.get("/api/trips/available").json["trips"]
    assert [trip["id"] for trip in available] == [trip_id]
    assert send(rider, "POST", f"/api/trips/{trip_id}/accept").status_code == 200
    assert send(rider, "POST", f"/api/trips/{trip_id}/pickup").status_code == 200

    for order_id in order_ids:
        detail = customer.get(f"/api/orders/{order_id}").json["order"]
        assert detail["status"] == "OUT_FOR_DELIVERY"
        assert detail["paymentStatus"] == "PENDING"

    drops = rider.get("/api/trips/current").json["trip"]["orders"]
    for index, drop in enumerate(drops):
        response = send(rider, "POST", f"/api/trips/{trip_id}/deliver", {"orderId": drop["id"]})
        assert response.status_code == 200, response.json
        expected = "COMPLETED" if index == len(drops) - 1 else "IN_PROGRESS"
        assert response.json["trip"]["status"] == expected

    for order_id in order_ids:
        detail = customer.get(f"/api/orders/{order_id}").json["order"]
        assert detail["status"] == "DELIVERED"
        assert detail["paymentStatus"] == "PAID"
        assert [entry["status"] for entry in detail["history"]] == [
            "PLACED",
            "ACCEPTED",
            "PREPARING",
            "PREPARED",
            "OUT_FOR_DELIVERY",
            "DELIVERED",
        ]
        review = send(
            customer,
            "POST",
            f"/api/orders/{order_id}/review",
            {"rating": 5, "comment": "Delivered as expected."},
        )
        assert review.status_code == 201, review.json

    assert rider.get("/api/trips/current").json == {"trip": None}
    assert [trip["id"] for trip in rider.get("/api/rider/trips/history").json["trips"]] == [trip_id]
    history = restaurant.get("/api/restaurant/orders/history").json["orders"]
    assert {order["id"] for order in history} == set(order_ids)
