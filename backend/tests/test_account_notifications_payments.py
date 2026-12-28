import hashlib
import hmac
import json
import re
import time
from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from flask_jwt_extended import create_access_token, decode_token

from backend.app import password_reset, payments
from backend.app.extensions import db
from backend.app.models import (
    MenuItem,
    Notification,
    OrderItem,
    OrderStatusHistory,
    PasswordResetToken,
    Payment,
    StripePayment,
    User,
)
from backend.app.time_utils import utc_now
from backend.tests.test_delivery_workflow_improvements import send, trip_id_for
from backend.tests.test_delivery_workflow_improvements import world as world
from backend.tests.test_ordering import (
    _add_to_cart,
    _create_user,
    _delete,
    _login,
    _post,
    _put,
)

WEBHOOK_SECRET = "whsec_test_signing_secret"


@pytest.fixture
def mailbox(app, monkeypatch):
    app.config.update(
        SMTP_HOST="smtp.example.test",
        SMTP_PORT="587",
        SMTP_USERNAME="mailer",
        SMTP_PASSWORD="mail-secret",
        SMTP_FROM="noreply@example.test",
        SMTP_SECURITY="starttls",
        FRONTEND_URL="https://food.example.test/",
    )
    messages = []
    monkeypatch.setattr(
        password_reset,
        "send_reset_email",
        lambda settings, recipient, link: messages.append((recipient, link)),
    )
    return messages


def reset_token(mailbox):
    match = re.search(r"#token=([A-Za-z0-9_-]+)$", mailbox[-1][1])
    assert match is not None
    return match.group(1)


def test_password_reset_is_generic_single_use_and_revokes_sessions(world, mailbox):
    app = world["app"]
    customer = world["customer"]
    anonymous = app.test_client()

    known = anonymous.post("/api/auth/forgot-password", json={"email": " CUSTOMER@example.test "})
    unknown = anonymous.post("/api/auth/forgot-password", json={"email": "nobody@example.test"})
    assert known.status_code == unknown.status_code == 200
    assert known.json == unknown.json
    assert len(mailbox) == 1
    token = reset_token(mailbox)
    assert mailbox[0][1] == f"https://food.example.test/reset-password#token={token}"

    with app.app_context():
        stored = db.session.execute(db.select(PasswordResetToken)).scalar_one()
        assert stored.token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert stored.token_hash != token
        assert stored.expires_at - stored.created_at == timedelta(minutes=30)

    for invalid in ("short", "x" * 129, None):
        response = anonymous.post(
            "/api/auth/reset-password", json={"token": token, "password": invalid}
        )
        assert response.status_code == 400

    refresh_csrf = customer.get_cookie("csrf_refresh_token").value
    response = anonymous.post(
        "/api/auth/reset-password", json={"token": token, "password": "new-password-123"}
    )
    assert response.status_code == 200, response.json
    assert customer.get("/api/auth/me").status_code == 401
    assert (
        customer.post("/api/auth/refresh", headers={"X-CSRF-TOKEN": refresh_csrf}).status_code
        == 401
    )
    assert world["restaurant"].get("/api/auth/me").status_code == 200

    reused = anonymous.post(
        "/api/auth/reset-password", json={"token": token, "password": "another-password"}
    )
    assert reused.status_code == 400
    assert (
        anonymous.post(
            "/api/auth/login",
            json={"email": "customer@example.test", "password": "correct-horse-7"},
        ).status_code
        == 401
    )
    login = anonymous.post(
        "/api/auth/login",
        json={"email": "customer@example.test", "password": "new-password-123"},
    )
    assert login.status_code == 200
    assert anonymous.get("/api/auth/me").status_code == 200


def test_legacy_sessions_survive_until_password_reset(world, mailbox):
    app = world["app"]
    customer = world["customer"]
    cookie = customer.get_cookie("access_token_cookie").value
    with app.app_context():
        claims = decode_token(cookie)
        legacy = create_access_token(
            identity=str(world["customer_id"]),
            additional_claims={"sid": claims["sid"], "session_exp": claims["session_exp"]},
        )
    customer.set_cookie("access_token_cookie", legacy)
    assert customer.get("/api/auth/me").status_code == 200

    app.test_client().post("/api/auth/forgot-password", json={"email": "customer@example.test"})
    response = app.test_client().post(
        "/api/auth/reset-password",
        json={"token": reset_token(mailbox), "password": "new-password-123"},
    )
    assert response.status_code == 200
    assert customer.get("/api/auth/me").status_code == 401


def test_expired_and_superseded_reset_tokens_and_pending_account(world, mailbox):
    app = world["app"]
    client = app.test_client()
    pending_id = _create_user(app, role="RIDER", email="pending@example.test")
    with app.app_context():
        user = db.session.get(User, pending_id)
        user.approval_status = "PENDING"
        user.is_active = False
        db.session.commit()

    client.post("/api/auth/forgot-password", json={"email": "pending@example.test"})
    first = reset_token(mailbox)
    client.post("/api/auth/forgot-password", json={"email": "pending@example.test"})
    second = reset_token(mailbox)
    assert first != second

    def reset(token):
        return client.post(
            "/api/auth/reset-password", json={"token": token, "password": "new-password-123"}
        )

    assert reset(first).status_code == 400
    with app.app_context():
        stored = db.session.execute(
            db.select(PasswordResetToken).where(
                PasswordResetToken.token_hash == hashlib.sha256(second.encode()).hexdigest()
            )
        ).scalar_one()
        stored.created_at = utc_now() - timedelta(minutes=31)
        stored.expires_at = utc_now() - timedelta(seconds=1)
        db.session.commit()
    assert reset(second).status_code == 400

    client.post("/api/auth/forgot-password", json={"email": "pending@example.test"})
    assert reset(reset_token(mailbox)).status_code == 200
    with app.app_context():
        user = db.session.get(User, pending_id)
        assert user.approval_status == "PENDING"
        assert user.is_active is False


def test_password_reset_unavailable_without_smtp_and_rate_limited(world):
    app = world["app"]
    app.config.update(SMTP_HOST="", SMTP_FROM="")
    client = app.test_client()
    known = client.post("/api/auth/forgot-password", json={"email": "customer@example.test"})
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.test"})
    assert known.status_code == unknown.status_code == 503
    assert known.json == unknown.json

    app.config["AUTH_RATE_LIMITS"] = {
        "forgot-password": (2, 900),
        "reset-password": (1, 900),
    }
    assert (
        client.post(
            "/api/auth/forgot-password", json={"email": "customer@example.test"}
        ).status_code
        == 429
    )
    assert client.post("/api/auth/reset-password", json={}).status_code == 400
    assert client.post("/api/auth/reset-password", json={}).status_code == 429


@pytest.mark.parametrize("security", ["starttls", "ssl", "none"])
def test_smtp_transport_security(monkeypatch, security):
    plain = MagicMock()
    secure = MagicMock()
    monkeypatch.setattr(password_reset.smtplib, "SMTP", plain)
    monkeypatch.setattr(password_reset.smtplib, "SMTP_SSL", secure)
    settings = {
        "host": "smtp.example.test",
        "port": 587,
        "sender": "noreply@example.test",
        "username": "mailer",
        "password": "secret",
        "security": security,
    }
    password_reset.send_reset_email(settings, "customer@example.test", "https://example.test/reset")
    factory = secure if security == "ssl" else plain
    server = factory.return_value.__enter__.return_value
    assert server.starttls.called is (security == "starttls")
    server.login.assert_called_once_with("mailer", "secret")
    message = server.send_message.call_args.args[0]
    assert message["To"] == "customer@example.test"
    assert message["Subject"] == "Reset your Food Delivery password"
    plain = message.get_body(preferencelist=("plain",)).get_content()
    html = message.get_body(preferencelist=("html",)).get_content()
    assert "https://example.test/reset" in plain
    assert "expires in 30 minutes" in plain
    assert "Reset your password" in html
    assert "https://example.test/reset" in html


def test_smtp_failure_does_not_reveal_account_or_log_token(world, mailbox, monkeypatch, caplog):
    def fail(settings, recipient, link):
        raise OSError(link)

    monkeypatch.setattr(password_reset, "send_reset_email", fail)
    response = (
        world["app"]
        .test_client()
        .post("/api/auth/forgot-password", json={"email": "customer@example.test"})
    )
    assert response.status_code == 200
    assert "Password reset email could not be sent" in caplog.text
    assert "token=" not in caplog.text


def notification_data(client):
    response = client.get("/api/notifications")
    assert response.status_code == 200, response.json
    return response.json


def test_notifications_follow_order_lifecycle_and_are_private(world):
    app = world["app"]
    order_id = world["place"]()
    trip_id = trip_id_for(app, order_id)
    assert notification_data(world["rider"])["notifications"] == []

    for status in ("ACCEPTED", "PREPARING", "PREPARED"):
        assert (
            send(
                world["restaurant"],
                "PATCH",
                f"/api/orders/{order_id}/status",
                {"status": status},
            ).status_code
            == 200
        )
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/accept").status_code == 200
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/pickup").status_code == 200
    assert (
        send(
            world["rider"], "POST", f"/api/trips/{trip_id}/deliver", {"orderId": order_id}
        ).status_code
        == 200
    )

    customer = notification_data(world["customer"])
    assert customer["unreadCount"] == 7
    assert len(customer["notifications"]) == 7
    assert all(item["orderId"] == order_id for item in customer["notifications"])
    messages = [item["message"] for item in customer["notifications"]]
    assert messages[0].endswith("has been delivered.")
    assert sum("rider has been assigned" in message for message in messages) == 1
    assert all("12 Home Road" not in message for message in messages)
    assert len(notification_data(world["restaurant"])["notifications"]) == 7
    assert len(notification_data(world["rider"])["notifications"]) == 3

    notification_id = customer["notifications"][0]["id"]
    assert (
        send(world["restaurant"], "POST", f"/api/notifications/{notification_id}/read").status_code
        == 404
    )
    assert world["customer"].post(f"/api/notifications/{notification_id}/read").status_code == 401
    assert (
        send(world["customer"], "POST", f"/api/notifications/{notification_id}/read").status_code
        == 200
    )
    assert notification_data(world["customer"])["unreadCount"] == 6
    assert send(world["customer"], "POST", "/api/notifications/read-all").status_code == 200
    assert notification_data(world["customer"])["unreadCount"] == 0
    assert notification_data(world["restaurant"])["unreadCount"] == 7


def test_notification_rollback_cancellation_limit_and_authorization(world):
    app = world["app"]
    order_id = world["place"]()
    with app.app_context():
        before = len(db.session.execute(db.select(Notification)).scalars().all())
        db.session.add(
            OrderStatusHistory(order_id=order_id, from_status="PLACED", to_status="ACCEPTED")
        )
        db.session.flush()
        db.session.rollback()
        assert len(db.session.execute(db.select(Notification)).scalars().all()) == before

    response = send(
        world["restaurant"], "PATCH", f"/api/orders/{order_id}/status", {"status": "CANCELLED"}
    )
    assert response.status_code == 200
    assert notification_data(world["customer"])["notifications"][0]["message"].endswith(
        "was rejected by the restaurant."
    )

    with app.app_context():
        db.session.add_all(
            [
                Notification(
                    user_id=world["customer_id"], order_id=order_id, message=f"Update {index}"
                )
                for index in range(35)
            ]
        )
        db.session.commit()
    data = notification_data(world["customer"])
    assert len(data["notifications"]) == 30
    assert data["unreadCount"] == 37
    assert data["notifications"][0]["message"] == "Update 34"

    assert app.test_client().get("/api/notifications").status_code == 401
    with app.app_context():
        user = db.session.get(User, world["customer_id"])
        user.approval_status = "PENDING"
        db.session.commit()
    assert world["customer"].get("/api/notifications").status_code == 401


class FakeStripe:
    def __init__(self):
        self.sessions = {}
        self.idempotent = {}
        self.refunds = []
        self.calls = []
        self.fail = set()

    def __call__(self, method, path, data=None, *, idempotency_key=None):
        self.calls.append((method, path, data, idempotency_key))
        if (method, path) in self.fail or path in self.fail:
            raise payments.PaymentProviderError("Simulated failure.")
        if method == "POST" and path == "/checkout/sessions":
            if idempotency_key in self.idempotent:
                return dict(self.sessions[self.idempotent[idempotency_key]])
            session_id = f"cs_test_{len(self.sessions) + 1}"
            metadata = {
                key[len("metadata[") : -1]: value
                for key, value in data.items()
                if key.startswith("metadata[")
            }
            self.sessions[session_id] = {
                "id": session_id,
                "mode": data["mode"],
                "status": "open",
                "payment_status": "unpaid",
                "url": f"https://checkout.stripe.com/c/pay/{session_id}",
                "amount_total": int(data["line_items[0][price_data][unit_amount]"]),
                "currency": data["line_items[0][price_data][currency]"],
                "metadata": metadata,
                "payment_intent": None,
            }
            self.idempotent[idempotency_key] = session_id
            return dict(self.sessions[session_id])
        if method == "GET" and path.startswith("/checkout/sessions/"):
            return dict(self.sessions[path.rsplit("/", 1)[1]])
        if method == "POST" and path.endswith("/expire"):
            session_id = path.split("/")[3]
            session = self.sessions[session_id]
            if session["status"] != "open":
                raise payments.PaymentProviderError("Session is not open.")
            session["status"] = "expired"
            return dict(session)
        if method == "GET" and path == "/refunds":
            return {
                "data": [
                    refund
                    for refund in self.refunds
                    if refund["payment_intent"] == data["payment_intent"]
                ]
            }
        if method == "POST" and path == "/refunds":
            refund = {
                "id": f"re_{len(self.refunds) + 1}",
                "status": "succeeded",
                "amount": int(data["amount"]),
                "currency": "inr",
                "payment_intent": data["payment_intent"],
            }
            self.refunds.append(refund)
            return dict(refund)
        raise AssertionError(f"Unexpected Stripe call: {method} {path}")

    def complete(self, session_id=None):
        session = self.sessions[session_id or next(reversed(self.sessions))]
        session["status"] = "complete"
        session["payment_status"] = "paid"
        session["payment_intent"] = "pi_" + session["id"].removeprefix("cs_")
        return dict(session)


@pytest.fixture
def stripe(world, monkeypatch):
    world["app"].config.update(
        STRIPE_SECRET_KEY="sk_test_example",
        STRIPE_WEBHOOK_SECRET=WEBHOOK_SECRET,
        FRONTEND_URL="https://food.example.test",
    )
    fake = FakeStripe()
    monkeypatch.setattr(payments, "_stripe_request", fake)
    return fake


def place_online(world, delivery_type="EXPRESS"):
    customer = world["customer"]
    added = _add_to_cart(customer, world["restaurant_id"], world["item_id"])
    assert added.status_code == 200, added.json
    response = _post(
        customer,
        "/api/orders",
        json={
            "addressId": world["address_id"],
            "deliveryType": delivery_type,
            "paymentMethod": "ONLINE",
        },
    )
    assert response.status_code == 201, response.json
    return response.json["order"]["id"]


def webhook(world, checkout, *, timestamp=None, signature=None, event_type=None):
    body = json.dumps(
        {
            "id": "evt_test",
            "type": event_type or "checkout.session.completed",
            "data": {"object": checkout},
        }
    ).encode()
    timestamp = int(time.time()) if timestamp is None else timestamp
    if signature is None:
        signature = hmac.new(
            WEBHOOK_SECRET.encode(), str(timestamp).encode() + b"." + body, hashlib.sha256
        ).hexdigest()
    return (
        world["app"]
        .test_client()
        .post(
            "/api/payments/stripe/webhook",
            data=body,
            content_type="application/json",
            headers={"Stripe-Signature": f"t={timestamp},v1={signature}"},
        )
    )


def payment_state(world, order_id):
    with world["app"].app_context():
        payment = db.session.execute(
            db.select(Payment).where(Payment.order_id == order_id)
        ).scalar_one()
        return payment.payment_method, payment.payment_status, payment.paid_at


def start_checkout(world, order_id):
    response = send(world["customer"], "POST", f"/api/orders/{order_id}/payment")
    assert response.status_code == 200, response.json
    return response.json["url"]


def test_online_payment_configuration_and_checkout_reuse(world, stripe):
    app = world["app"]
    customer = world["customer"]
    assert customer.get("/api/customer/cart").json["configuration"]["onlinePaymentsEnabled"] is True
    order_id = place_online(world)
    assert customer.get(f"/api/orders/{order_id}").json["order"]["paymentMethod"] == "ONLINE"
    assert customer.get("/api/orders").json["orders"][0]["paymentMethod"] == "ONLINE"

    assert send(world["restaurant"], "POST", f"/api/orders/{order_id}/payment").status_code == 403
    _create_user(app, email="other@example.test")
    other = app.test_client()
    _login(other, email="other@example.test")
    assert send(other, "POST", f"/api/orders/{order_id}/payment").status_code == 404

    first = start_checkout(world, order_id)
    assert start_checkout(world, order_id) == first
    assert len(stripe.sessions) == 1
    creation = next(call for call in stripe.calls if call[:2] == ("POST", "/checkout/sessions"))
    assert creation[2]["line_items[0][price_data][unit_amount]"] == "16550"
    assert creation[2]["line_items[0][price_data][currency]"] == "inr"
    assert creation[2]["success_url"] == (
        f"https://food.example.test/orders/{order_id}?payment=success"
    )
    assert creation[2]["cancel_url"] == (
        f"https://food.example.test/orders/{order_id}?payment=cancelled"
    )
    assert (
        customer.get(f"/api/orders/{order_id}?payment=success").json["order"]["paymentStatus"]
        == "PENDING"
    )

    stripe.sessions["cs_test_1"]["status"] = "expired"
    assert start_checkout(world, order_id) != first
    assert len(stripe.sessions) == 2

    cod = world["place"]()
    assert payment_state(world, cod)[:2] == ("COD", "PENDING")
    assert send(customer, "POST", f"/api/orders/{cod}/payment").status_code == 409

    app.config["STRIPE_WEBHOOK_SECRET"] = ""
    assert (
        customer.get("/api/customer/cart").json["configuration"]["onlinePaymentsEnabled"] is False
    )
    assert send(customer, "POST", f"/api/orders/{order_id}/payment").status_code == 503


def test_webhook_verification_and_paid_online_delivery(world, stripe):
    app = world["app"]
    order_id = place_online(world)
    trip_id = trip_id_for(app, order_id)
    start_checkout(world, order_id)

    assert (
        send(
            world["restaurant"],
            "PATCH",
            f"/api/orders/{order_id}/status",
            {"status": "ACCEPTED"},
        ).status_code
        == 409
    )
    assert (
        send(
            world["restaurant"],
            "PATCH",
            f"/api/restaurant/trips/{trip_id}/status",
            {"status": "ACCEPTED"},
        ).status_code
        == 409
    )
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/accept").status_code == 409

    completed = stripe.complete()
    assert webhook(world, completed, signature="0" * 64).status_code == 400
    assert webhook(world, completed, timestamp=int(time.time()) - 301).status_code == 400
    assert webhook(world, {**completed, "amount_total": 1}).status_code == 400
    assert webhook(world, {**completed, "currency": "usd"}).status_code == 400
    assert payment_state(world, order_id)[1] == "PENDING"

    unpaid = {**completed, "payment_status": "unpaid"}
    assert webhook(world, unpaid).status_code == 200
    assert payment_state(world, order_id)[1] == "PENDING"

    assert webhook(world, completed).status_code == 200
    paid = payment_state(world, order_id)
    assert paid[1] == "PAID"
    assert webhook(world, completed).status_code == 200
    assert payment_state(world, order_id) == paid

    for status in ("ACCEPTED", "PREPARING", "PREPARED"):
        assert (
            send(
                world["restaurant"],
                "PATCH",
                f"/api/orders/{order_id}/status",
                {"status": status},
            ).status_code
            == 200
        )
    available = world["rider"].get("/api/trips/available").json["trips"]
    assert available[0]["orders"][0]["paymentMethod"] == "ONLINE"
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/accept").status_code == 200

    with app.app_context():
        payment = db.session.execute(
            db.select(Payment).where(Payment.order_id == order_id)
        ).scalar_one()
        payment.payment_status = "PENDING"
        payment.paid_at = None
        db.session.commit()
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/pickup").status_code == 409
    assert webhook(world, completed).status_code == 200
    paid = payment_state(world, order_id)

    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/pickup").status_code == 200
    delivered = send(world["rider"], "POST", f"/api/trips/{trip_id}/deliver", {"orderId": order_id})
    assert delivered.status_code == 200, delivered.json
    assert delivered.json["order"]["paymentMethod"] == "ONLINE"
    assert payment_state(world, order_id) == paid
    assert stripe.refunds == []


def test_cancel_unpaid_order_expires_checkout_and_refunds_late_payment(world, stripe):
    order_id = place_online(world)
    start_checkout(world, order_id)
    path = "/checkout/sessions/cs_test_1"
    stripe.fail.add(path)
    failed = send(world["customer"], "POST", f"/api/orders/{order_id}/cancel", {})
    assert failed.status_code == 503
    assert world["customer"].get(f"/api/orders/{order_id}").json["order"]["status"] == "PLACED"

    stripe.fail.clear()
    response = send(world["customer"], "POST", f"/api/orders/{order_id}/cancel", {})
    assert response.status_code == 200, response.json
    assert stripe.sessions["cs_test_1"]["status"] == "expired"
    assert payment_state(world, order_id)[1] == "CANCELLED"

    late = stripe.complete()
    stripe.fail.add(("POST", "/refunds"))
    assert webhook(world, late).status_code == 503
    assert payment_state(world, order_id)[1] == "PAID"
    stripe.fail.clear()
    assert webhook(world, late).status_code == 200
    assert payment_state(world, order_id) == ("ONLINE", "REFUNDED", None)
    assert webhook(world, late).status_code == 200
    assert len(stripe.refunds) == 1


@pytest.mark.parametrize("actor", ["customer", "restaurant"])
def test_paid_cancellation_refunds_once_and_retries_failures(world, stripe, actor):
    order_id = place_online(world)
    start_checkout(world, order_id)
    assert webhook(world, stripe.complete()).status_code == 200

    def cancel():
        if actor == "customer":
            return send(world["customer"], "POST", f"/api/orders/{order_id}/cancel", {})
        return send(
            world["restaurant"],
            "PATCH",
            f"/api/orders/{order_id}/status",
            {"status": "CANCELLED"},
        )

    stripe.fail.add(("POST", "/refunds"))
    assert cancel().status_code == 503
    assert payment_state(world, order_id)[1] == "PAID"
    assert world["customer"].get(f"/api/orders/{order_id}").json["order"]["status"] == "PLACED"

    stripe.fail.clear()
    assert cancel().status_code == 200
    assert payment_state(world, order_id) == ("ONLINE", "REFUNDED", None)
    assert len(stripe.refunds) == 1
    assert stripe.refunds[0]["amount"] == 16550
    refund_call = [call for call in stripe.calls if call[:2] == ("POST", "/refunds")][-1]
    assert refund_call[3]
    assert cancel().status_code == 409
    assert len(stripe.refunds) == 1


def test_cancellation_refunds_completed_checkout_before_webhook(world, stripe):
    order_id = place_online(world)
    start_checkout(world, order_id)
    completed = stripe.complete()
    assert send(world["customer"], "POST", f"/api/orders/{order_id}/cancel", {}).status_code == 200
    assert payment_state(world, order_id)[1] == "REFUNDED"
    assert webhook(world, completed).status_code == 200
    assert len(stripe.refunds) == 1


def test_lost_checkout_response_is_recovered(world, stripe, monkeypatch):
    order_id = place_online(world)
    original = stripe.__call__

    def lose_response(method, path, data=None, *, idempotency_key=None):
        result = original(method, path, data, idempotency_key=idempotency_key)
        if method == "POST" and path == "/checkout/sessions":
            raise payments.PaymentProviderError("Lost response.")
        return result

    monkeypatch.setattr(payments, "_stripe_request", lose_response)
    assert send(world["customer"], "POST", f"/api/orders/{order_id}/payment").status_code == 503
    with world["app"].app_context():
        record = db.session.execute(db.select(StripePayment)).scalar_one()
        assert record.checkout_session_id is None

    monkeypatch.setattr(payments, "_stripe_request", stripe)
    assert send(world["customer"], "POST", f"/api/orders/{order_id}/cancel", {}).status_code == 200
    assert len(stripe.sessions) == 1
    assert stripe.sessions["cs_test_1"]["status"] == "expired"
    assert payment_state(world, order_id)[1] == "CANCELLED"


def test_removed_menu_item_name_can_be_reused_and_history_is_preserved(world):
    app = world["app"]
    restaurant = world["restaurant"]
    order_id = world["place"]()
    item_id = world["item_id"]

    duplicate = _post(
        restaurant,
        "/api/restaurant/menu",
        json={"restaurantId": world["restaurant_id"], "name": "paneer bowl", "price": "100"},
    )
    assert duplicate.status_code == 409
    assert _delete(restaurant, f"/api/restaurant/menu-items/{item_id}").status_code == 200

    created = _post(
        restaurant,
        "/api/restaurant/menu",
        json={"restaurantId": world["restaurant_id"], "name": "Paneer Bowl", "price": "150"},
    )
    assert created.status_code == 201, created.json
    replacement_id = created.json["item"]["id"]
    assert replacement_id != item_id

    assert _delete(restaurant, f"/api/restaurant/menu-items/{replacement_id}").status_code == 200
    renamed = _put(
        restaurant,
        f"/api/menu-items/{world['second_item_id']}",
        json={"name": "Paneer Bowl"},
    )
    assert renamed.status_code == 200, renamed.json

    another = _post(
        restaurant,
        "/api/restaurant/menu",
        json={"restaurantId": world["restaurant_id"], "name": "Another Item", "price": "50"},
    )
    assert another.status_code == 201
    conflict = _put(
        restaurant,
        f"/api/menu-items/{another.json['item']['id']}",
        json={"name": "PANEER BOWL"},
    )
    assert conflict.status_code == 409

    with app.app_context():
        snapshot = db.session.execute(
            db.select(OrderItem).where(OrderItem.order_id == order_id)
        ).scalar_one()
        assert snapshot.menu_item_id == item_id
        assert snapshot.item_name_snapshot == "Paneer Bowl"
        assert str(snapshot.unit_price_snapshot) == "125.50"
        assert db.session.get(MenuItem, item_id).is_active is False
