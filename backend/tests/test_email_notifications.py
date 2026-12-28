import smtplib
from unittest.mock import MagicMock

import pytest

from backend.app import email_service
from backend.app.extensions import db
from backend.app.models import OrderStatusHistory, User
from backend.tests import test_rider_verification as verification
from backend.tests.test_delivery_workflow_improvements import send, trip_id_for
from backend.tests.test_delivery_workflow_improvements import world as world
from backend.tests.test_ordering import _create_user, _login


@pytest.fixture
def smtp(app, monkeypatch):
    app.config.update(
        SMTP_HOST="smtp.example.test",
        SMTP_PORT="587",
        SMTP_USERNAME="mailer",
        SMTP_PASSWORD="mail-secret",
        SMTP_FROM="noreply@example.test",
        SMTP_SECURITY="starttls",
        FRONTEND_URL="https://food.example.test/",
        AUTH_RATE_LIMITS={"login": (100, 900), "register": (100, 900)},
    )
    factory = MagicMock()
    server = factory.return_value.__enter__.return_value
    messages = []
    server.send_message.side_effect = lambda message: messages.append(message)
    monkeypatch.setattr(email_service.smtplib, "SMTP", factory)
    return messages, server


def received(messages, recipient):
    return [message for message in messages if message["To"] == recipient]


def email_text(message):
    part = message.get_body(preferencelist=("plain",))
    assert part is not None
    return part.get_content()


def email_html(message):
    part = message.get_body(preferencelist=("html",))
    assert part is not None
    return part.get_content()


def registration(role, email):
    payload = {
        "fullName": "New User",
        "email": email,
        "password": verification.PASSWORD,
        "role": role,
        "phone": "9876543210",
    }
    if role == "RIDER":
        payload["vehicleType"] = "BICYCLE"
    elif role == "RESTAURANT":
        payload.update(
            restaurantName="New Restaurant",
            addressText="10 Main Road",
            city="Jaipur",
            stateProvince="Rajasthan",
        )
    return payload


@pytest.mark.parametrize("role", ["CUSTOMER", "RESTAURANT", "RIDER"])
def test_registration_sends_role_specific_email_once(app, smtp, role):
    messages, _ = smtp
    client = app.test_client()
    payload = registration(role, "new@example.test")
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == (201 if role == "CUSTOMER" else 202), response.json
    assert len(messages) == 1
    message = messages[0]
    assert message["To"] == "new@example.test"
    assert message["From"] == "noreply@example.test"
    body = email_text(message)
    html = email_html(message)
    assert "Hello New User," in body
    assert verification.PASSWORD not in body
    assert verification.PASSWORD not in html
    assert "Food Delivery" in html
    assert "#087c62" in html
    if role == "CUSTOMER":
        assert message["Subject"] == "Welcome to Food Delivery"
        assert "browse restaurants" in html
        assert "Welcome to Food Delivery." in body
    else:
        assert "Thank you for applying to Food Delivery as a" in body
        assert "Thank you for applying to Food Delivery as a" in html
        assert "awaiting admin approval" in body
        assert "awaiting admin approval" in html
    if role == "RIDER":
        assert "verification documents" in body

    duplicate = app.test_client().post("/api/auth/register", json=payload)
    assert duplicate.status_code == 409
    invalid = app.test_client().post("/api/auth/register", json={"email": "invalid"})
    assert invalid.status_code == 400
    assert len(messages) == 1


@pytest.mark.parametrize("decision", ["APPROVE", "REJECT"])
def test_restaurant_receives_application_decision(app, smtp, decision):
    messages, _ = smtp
    _create_user(app, role="ADMIN")
    admin = app.test_client()
    _login(admin, role="ADMIN")
    applicant = app.test_client()
    payload = registration("RESTAURANT", "applicant@example.test")
    assert applicant.post("/api/auth/register", json=payload).status_code == 202
    with app.app_context():
        user_id = db.session.execute(
            db.select(User.id).where(User.email == "applicant@example.test")
        ).scalar_one()
    messages.clear()

    unauthorized = app.test_client().post(
        f"/api/auth/applications/{user_id}/decision", json={"decision": decision}
    )
    assert unauthorized.status_code == 401
    assert messages == []

    response = verification.decide(admin, user_id, decision, reason="Review note")
    assert response.status_code == 200, response.json
    assert len(messages) == 1
    assert messages[0]["To"] == "applicant@example.test"
    expected = "approved" if decision == "APPROVE" else "rejected"
    assert messages[0]["Subject"].endswith(expected)
    if decision == "REJECT":
        assert "Reason: Review note" in email_text(messages[0])
        assert "Reason:" in email_html(messages[0])
        assert "Review note" in email_html(messages[0])

    assert verification.decide(admin, user_id, decision).status_code == 409
    assert len(messages) == 1

    if decision == "REJECT":
        assert applicant.post("/api/auth/register", json=payload).status_code == 202
        assert len(messages) == 2
        assert "awaiting admin approval" in email_text(messages[-1])


@pytest.mark.parametrize("decision", ["APPROVE", "REJECT"])
def test_rider_receives_application_decision_without_identity_details(app, smtp, decision):
    messages, _ = smtp
    rider_id = verification.create_user(app, "rider@example.test")
    verification.create_user(app, "admin@example.test", role="ADMIN", status="APPROVED")
    rider = verification.login(app, "rider@example.test")
    admin = verification.login(app, "admin@example.test")

    assert verification.decide(admin, rider_id, identityVerified=True).status_code == 409
    assert messages == []
    submitted = verification.submit_all(rider, name="Asha Identity")
    response = verification.decide(
        admin,
        rider_id,
        decision,
        identityVerified=True,
        revision=submitted["revision"],
        reason="Please check your documents" if decision == "REJECT" else None,
    )
    assert response.status_code == 200, response.json
    assert len(messages) == 1
    assert messages[0]["To"] == "rider@example.test"
    assert "rider application" in messages[0]["Subject"]
    assert messages[0]["Subject"].endswith("approved" if decision == "APPROVE" else "rejected")
    assert "Asha Identity" not in email_text(messages[0])
    assert "Asha Identity" not in email_html(messages[0])


def test_order_lifecycle_emails_customer_through_delivery(world, smtp):
    messages, _ = smtp
    app = world["app"]
    order_id = world["place"]()
    trip_id = trip_id_for(app, order_id)
    assert len(received(messages, "restaurant@example.test")) == 1

    for status in ("ACCEPTED", "PREPARING", "PREPARED"):
        response = send(
            world["restaurant"], "PATCH", f"/api/orders/{order_id}/status", {"status": status}
        )
        assert response.status_code == 200
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/accept").status_code == 200
    assert send(world["rider"], "POST", f"/api/trips/{trip_id}/pickup").status_code == 200
    delivered = send(world["rider"], "POST", f"/api/trips/{trip_id}/deliver", {"orderId": order_id})
    assert delivered.status_code == 200

    customer = received(messages, "customer@example.test")
    assert len(customer) == 7
    expected = [
        ("has been placed", "Order placed"),
        ("has been accepted by the restaurant", "Accepted"),
        ("is being prepared", "Preparing your food"),
        ("has been prepared and is ready for pickup", "Ready for pickup"),
        ("A rider has been assigned", "Rider assigned"),
        ("is on the way", "On the way"),
        ("has been delivered", "Delivered"),
    ]
    for message, (text, label) in zip(customer, expected, strict=True):
        body = email_text(message)
        html = email_html(message)
        assert text in body
        assert text in html
        assert label in body
        assert label in html
        assert "Paneer Bowl" in body
        assert "Paneer Bowl" in html
        assert "Total: INR" in body
        assert "INR" in html
        assert f"https://food.example.test/orders/{order_id}" in body
        assert f"https://food.example.test/orders/{order_id}" in html
        assert "12 Home Road" not in body
        assert "12 Home Road" not in html
    assert "to be paid on delivery" in email_text(customer[0])
    assert "The kitchen is preparing your food now." in email_text(customer[2])
    assert "waiting for the rider to pick it up" in email_text(customer[3])
    assert "paid." in email_text(customer[-1])

    restaurant_mail = received(messages, "restaurant@example.test")
    assert len(restaurant_mail) == 1
    assert "Paneer Bowl" not in email_text(restaurant_mail[0])
    assert "Paneer Bowl" not in email_html(restaurant_mail[0])
    rider = received(messages, "rider@example.test")
    assert len(rider) == 1
    assert "rider has been assigned" in email_text(rider[0])
    assert "Paneer Bowl" not in email_text(rider[0])
    assert "Paneer Bowl" not in email_html(rider[0])

    count = len(messages)
    repeated = send(world["rider"], "POST", f"/api/trips/{trip_id}/deliver", {"orderId": order_id})
    assert repeated.status_code == 404
    assert len(messages) == count


@pytest.mark.parametrize("actor", ["customer", "restaurant"])
def test_cancellation_and_rejection_send_emails(world, smtp, actor):
    messages, _ = smtp
    order_id = world["place"]("SAVER")
    messages.clear()
    if actor == "customer":
        response = send(world["customer"], "POST", f"/api/orders/{order_id}/cancel", {})
    else:
        response = send(
            world["restaurant"],
            "PATCH",
            f"/api/orders/{order_id}/status",
            {"status": "CANCELLED"},
        )
    assert response.status_code == 200, response.json
    customer = received(messages, "customer@example.test")
    assert len(customer) == 1
    body = email_text(customer[0])
    assert (
        "has been cancelled" if actor == "customer" else "was rejected by the restaurant"
    ) in body
    assert "Payment: cancelled." in body
    assert len(received(messages, "restaurant@example.test")) == (1 if actor == "customer" else 0)


def test_saver_batch_sends_email_for_each_order(world, smtp):
    messages, _ = smtp
    first = world["place"]("SAVER")
    second = world["place"]("SAVER")
    trip_id = trip_id_for(world["app"], first)
    assert trip_id_for(world["app"], second) == trip_id
    messages.clear()
    response = send(
        world["restaurant"],
        "PATCH",
        f"/api/restaurant/trips/{trip_id}/status",
        {"status": "ACCEPTED"},
    )
    assert response.status_code == 200, response.json
    customer = received(messages, "customer@example.test")
    assert len(customer) == 2
    assert {f"/orders/{first}", f"/orders/{second}"} == {
        email_text(message).strip().split("https://food.example.test")[-1] for message in customer
    }


@pytest.mark.parametrize("end", ["rollback", "close"])
def test_uncommitted_changes_do_not_send_email(world, smtp, end):
    messages, _ = smtp
    order_id = world["place"]()
    messages.clear()
    with world["app"].app_context():
        db.session.add(
            OrderStatusHistory(order_id=order_id, from_status="PLACED", to_status="ACCEPTED")
        )
        db.session.flush()
        assert messages == []
        if end == "rollback":
            db.session.rollback()
        else:
            db.session.remove()
        db.session.commit()
    assert messages == []


def test_email_is_sent_only_after_commit(world, smtp):
    messages, server = smtp
    order_id = world["place"]()
    messages.clear()
    observed = []
    app = world["app"]

    def capture(message):
        with db.engine.connect() as connection:
            observed.append(
                connection.execute(
                    db.select(OrderStatusHistory.id).where(
                        OrderStatusHistory.order_id == order_id,
                        OrderStatusHistory.to_status == "ACCEPTED",
                    )
                ).first()
            )
        messages.append(message)

    server.send_message.side_effect = capture
    with app.app_context():
        db.session.add(
            OrderStatusHistory(order_id=order_id, from_status="PLACED", to_status="ACCEPTED")
        )
        db.session.commit()
    assert len(messages) == 1
    assert observed[0] is not None


def test_smtp_failure_keeps_registration_and_orders_successful(world, smtp, caplog):
    _, server = smtp
    server.send_message.side_effect = smtplib.SMTPException("private details")
    response = (
        world["app"]
        .test_client()
        .post("/api/auth/register", json=registration("CUSTOMER", "failure@example.test"))
    )
    assert response.status_code == 201, response.json
    order_id = world["place"]()
    assert world["customer"].get(f"/api/orders/{order_id}").status_code == 200
    assert "Notification email could not be sent" in caplog.text
    assert "private details" not in caplog.text

    email_service.smtplib.SMTP.side_effect = OSError("connection failed")
    response = send(world["customer"], "POST", f"/api/orders/{order_id}/cancel", {})
    assert response.status_code == 200
    assert "Notification emails could not be sent" in caplog.text


def test_unconfigured_email_does_not_block_orders_or_registration(world, smtp):
    messages, _ = smtp
    app = world["app"]
    app.config.update(SMTP_HOST="", SMTP_FROM="")
    response = app.test_client().post(
        "/api/auth/register", json=registration("CUSTOMER", "offline@example.test")
    )
    assert response.status_code == 201
    world["place"]()
    assert messages == []
    notifications = world["customer"].get("/api/notifications").json["notifications"]
    assert len(notifications) == 1


def test_background_worker_delivers_notification_emails(world, smtp):
    messages, _ = smtp
    world["app"].config["NOTIFICATION_EMAIL_ASYNC"] = True
    world["place"]()
    email_service._jobs.join()
    assert len(received(messages, "customer@example.test")) == 1
