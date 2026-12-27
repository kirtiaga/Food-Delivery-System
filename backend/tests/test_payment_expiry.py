from datetime import timedelta

import pytest

from backend.app import payment_expiry
from backend.app.extensions import db
from backend.app.models import CustomerOrder, DeliveryTrip, Notification, OrderStatusHistory
from backend.app.payments import PaymentProviderError
from backend.app.time_utils import utc_now
from backend.tests.test_account_notifications_payments import (
    payment_state,
    place_online,
    start_checkout,
    webhook,
)
from backend.tests.test_account_notifications_payments import stripe as stripe
from backend.tests.test_delivery_workflow_improvements import send, trip_id_for
from backend.tests.test_delivery_workflow_improvements import world as world


def expire(world, now=None):
    with world["app"].app_context():
        return payment_expiry.cancel_expired_online_orders(now)


def status(world, order_id):
    return world["customer"].get(f"/api/orders/{order_id}").json["order"]["status"]


def make_old(world, order_id, minutes=31):
    with world["app"].app_context():
        order = db.session.get(CustomerOrder, order_id)
        order.placed_at = utc_now() - timedelta(minutes=minutes)
        db.session.commit()


@pytest.mark.parametrize("delivery_type", ["EXPRESS", "SAVER"])
@pytest.mark.parametrize("checkout", [False, True])
def test_unpaid_online_order_expires_and_releases_trip(world, stripe, delivery_type, checkout):
    app = world["app"]
    order_id = place_online(world, delivery_type)
    cod = world["place"]()
    if checkout:
        start_checkout(world, order_id)
    details = world["customer"].get(f"/api/orders/{order_id}").json["order"]
    assert details["paymentExpiresAt"]

    with app.app_context():
        placed = db.session.get(CustomerOrder, order_id).placed_at
    assert expire(world, placed + timedelta(minutes=29, seconds=59)) == 0
    assert status(world, order_id) == "PLACED"

    assert expire(world, placed + timedelta(minutes=30)) == 1
    assert expire(world, placed + timedelta(minutes=31)) == 0
    assert status(world, order_id) == "CANCELLED"
    assert payment_state(world, order_id)[1] == "CANCELLED"
    assert status(world, cod) == "PLACED"
    assert payment_state(world, cod)[1] == "PENDING"
    if checkout:
        assert stripe.sessions["cs_test_1"]["status"] == "expired"
    with app.app_context():
        trip_id = trip_id_for(app, order_id)
        assert db.session.get(DeliveryTrip, trip_id).trip_status == "CANCELLED"
        history = db.session.execute(
            db.select(OrderStatusHistory).where(
                OrderStatusHistory.order_id == order_id,
                OrderStatusHistory.to_status == "CANCELLED",
            )
        ).scalar_one()
        assert history.changed_by_user_id is None
        assert history.note == payment_expiry.EXPIRY_REASON
        assert db.session.execute(
            db.select(Notification).where(
                Notification.order_id == order_id,
                Notification.message.contains("cancelled"),
            )
        ).first()


@pytest.mark.parametrize("notify", [False, True])
def test_expiry_preserves_paid_orders_with_or_without_webhook(world, stripe, notify):
    order_id = place_online(world)
    start_checkout(world, order_id)
    completed = stripe.complete()
    if notify:
        assert webhook(world, completed).status_code == 200
    make_old(world, order_id)

    assert expire(world) == 0
    assert status(world, order_id) == "PLACED"
    assert payment_state(world, order_id)[1] == "PAID"
    assert stripe.refunds == []


def test_expiry_waits_for_delayed_payment(world, stripe):
    order_id = place_online(world)
    start_checkout(world, order_id)
    stripe.sessions["cs_test_1"]["status"] = "complete"
    make_old(world, order_id)
    assert expire(world) == 0
    assert status(world, order_id) == "PLACED"
    assert payment_state(world, order_id)[1] == "PENDING"


def test_provider_failure_keeps_order_and_other_orders_still_expire(world, stripe):
    first = place_online(world)
    start_checkout(world, first)
    second = place_online(world)
    make_old(world, first)
    make_old(world, second)
    stripe.fail.add("/checkout/sessions/cs_test_1")

    with pytest.raises(PaymentProviderError):
        expire(world)
    assert status(world, first) == "PLACED"
    assert payment_state(world, first)[1] == "PENDING"
    assert status(world, second) == "CANCELLED"

    stripe.fail.clear()
    assert expire(world) == 1
    assert status(world, first) == "CANCELLED"


def test_payment_completed_during_expiration_is_preserved(world, stripe, monkeypatch):
    from backend.app import payments

    order_id = place_online(world)
    start_checkout(world, order_id)
    make_old(world, order_id)

    def race(method, path, data=None, *, idempotency_key=None):
        if method == "POST" and path.endswith("/expire"):
            stripe.complete()
            raise PaymentProviderError("Payment completed.")
        return stripe(method, path, data, idempotency_key=idempotency_key)

    monkeypatch.setattr(payments, "_stripe_request", race)
    assert expire(world) == 0
    assert status(world, order_id) == "PLACED"
    assert payment_state(world, order_id)[1] == "PAID"


def test_mismatched_payment_does_not_cancel_or_mark_order_paid(world, stripe):
    order_id = place_online(world)
    start_checkout(world, order_id)
    stripe.complete()
    stripe.sessions["cs_test_1"]["amount_total"] = 1
    make_old(world, order_id)
    with pytest.raises(PaymentProviderError):
        expire(world)
    assert status(world, order_id) == "PLACED"
    assert payment_state(world, order_id)[1] == "PENDING"


def test_expired_order_cannot_start_payment_and_late_payment_is_refunded(world, stripe):
    app = world["app"]
    order_id = place_online(world)
    start_checkout(world, order_id)
    make_old(world, order_id)
    response = send(world["customer"], "POST", f"/api/orders/{order_id}/payment")
    assert response.status_code == 409

    result = app.test_cli_runner().invoke(args=["cancel-expired-online-orders"])
    assert result.exit_code == 0, result.output
    assert status(world, order_id) == "CANCELLED"

    late = stripe.complete()
    stripe.fail.add(("POST", "/refunds"))
    assert webhook(world, late).status_code == 503
    assert payment_state(world, order_id)[1] == "PAID"

    stripe.fail.clear()
    with app.app_context():
        assert payment_expiry.retry_cancelled_order_refunds() == 1
        assert payment_expiry.retry_cancelled_order_refunds() == 0
    assert payment_state(world, order_id)[1] == "REFUNDED"
    assert len(stripe.refunds) == 1


def test_configured_timeout_and_pagination(world, stripe, monkeypatch):
    app = world["app"]
    app.config["ONLINE_PAYMENT_TIMEOUT_MINUTES"] = 60
    first = place_online(world)
    second = place_online(world)
    make_old(world, first, 45)
    make_old(world, second, 61)
    assert expire(world) == 1
    assert status(world, first) == "PLACED"
    assert status(world, second) == "CANCELLED"

    third = place_online(world)
    make_old(world, first, 61)
    make_old(world, third, 61)
    monkeypatch.setattr(payment_expiry, "BATCH_SIZE", 1)
    assert expire(world) == 2


@pytest.mark.parametrize("value", ["0", "-1", "abc", "1.5", True])
def test_invalid_payment_timeout_is_rejected(app, value):
    app.config["ONLINE_PAYMENT_TIMEOUT_MINUTES"] = value
    with app.app_context(), pytest.raises(RuntimeError):
        payment_expiry.payment_timeout_minutes()
