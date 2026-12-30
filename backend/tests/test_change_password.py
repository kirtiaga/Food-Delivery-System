import re

from werkzeug.security import check_password_hash

from backend.app import password_reset
from backend.app.extensions import db
from backend.app.models import PasswordResetToken, User


def _register(client, **overrides):
    payload = {
        "fullName": "Taylor Customer",
        "email": "taylor@example.com",
        "password": "correct-horse-7",
        "phone": "+15551234567",
    }
    payload.update(overrides)
    return client.post("/api/auth/register", json=payload)


def _csrf_header(client):
    cookie = client.get_cookie("csrf_access_token")
    assert cookie is not None
    return {"X-CSRF-TOKEN": cookie.value}


def test_change_password_requires_authentication(client):
    response = client.post(
        "/api/auth/change-password",
        json={"currentPassword": "correct-horse-7", "newPassword": "new-password-9"},
    )
    assert response.status_code == 401


def test_change_password_requires_csrf(client):
    assert _register(client).status_code == 201
    response = client.post(
        "/api/auth/change-password",
        json={"currentPassword": "correct-horse-7", "newPassword": "new-password-9"},
    )
    assert response.status_code == 401


def test_change_password_rejects_wrong_current_password(client):
    assert _register(client).status_code == 201
    response = client.post(
        "/api/auth/change-password",
        json={"currentPassword": "wrong-password", "newPassword": "new-password-9"},
        headers=_csrf_header(client),
    )
    assert response.status_code == 400
    assert response.json == {"error": "Current password is incorrect."}


def test_change_password_updates_credentials_and_keeps_the_current_session(client, app):
    assert _register(client).status_code == 201
    old_access = client.get_cookie("access_token_cookie")
    old_refresh = client.get_cookie("refresh_token_cookie", path="/api/auth")
    old_access_csrf = client.get_cookie("csrf_access_token")
    old_refresh_csrf = client.get_cookie("csrf_refresh_token")

    response = client.post(
        "/api/auth/change-password",
        json={"currentPassword": "correct-horse-7", "newPassword": "new-password-9"},
        headers=_csrf_header(client),
    )
    assert response.status_code == 200
    assert response.json["user"]["email"] == "taylor@example.com"
    assert client.get("/api/auth/me").status_code == 200

    with app.app_context():
        user = db.session.execute(
            db.select(User).where(User.email == "taylor@example.com")
        ).scalar_one()
        assert check_password_hash(user.password_hash, "new-password-9")
        assert user.credential_version == 1

    client.set_cookie("access_token_cookie", old_access.value)
    client.set_cookie("refresh_token_cookie", old_refresh.value, path="/api/auth")
    client.set_cookie("csrf_access_token", old_access_csrf.value)
    client.set_cookie("csrf_refresh_token", old_refresh_csrf.value)
    assert client.get("/api/auth/me").status_code == 401

    login = client.post(
        "/api/auth/login",
        json={"email": "taylor@example.com", "password": "new-password-9"},
    )
    assert login.status_code == 200
    old_login = client.post(
        "/api/auth/login",
        json={"email": "taylor@example.com", "password": "correct-horse-7"},
    )
    assert old_login.status_code == 401


def test_change_password_cancels_unused_reset_links(client, app, monkeypatch):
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
    assert _register(client).status_code == 201
    anonymous = app.test_client()
    forgot = anonymous.post("/api/auth/forgot-password", json={"email": "taylor@example.com"})
    assert forgot.status_code == 200
    match = re.search(r"#token=([A-Za-z0-9_-]+)$", messages[-1][1])
    assert match is not None
    token = match.group(1)

    response = client.post(
        "/api/auth/change-password",
        json={"currentPassword": "correct-horse-7", "newPassword": "new-password-9"},
        headers=_csrf_header(client),
    )
    assert response.status_code == 200

    with app.app_context():
        stored = db.session.execute(db.select(PasswordResetToken)).scalar_one()
        assert stored.used_at is not None

    reset = app.test_client().post(
        "/api/auth/reset-password",
        json={"token": token, "password": "reset-password-1"},
    )
    assert reset.status_code == 400
