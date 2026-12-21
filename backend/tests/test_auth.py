from werkzeug.security import check_password_hash, generate_password_hash

from backend.app.extensions import db
from backend.app.models import User


def _register(client, **overrides):
    payload = {
        "fullName": "Taylor Customer",
        "email": "taylor@example.com",
        "password": "correct-horse-7",
        "phone": "+15551234567",
    }
    payload.update(overrides)
    return client.post("/api/auth/register", json=payload)


def _csrf_header(client, cookie_name="csrf_access_token"):
    cookie = client.get_cookie(cookie_name)
    assert cookie is not None
    return {"X-CSRF-TOKEN": cookie.value}


def test_register_creates_customer_and_sets_protected_session_cookies(client):
    client.application.config["JWT_COOKIE_SECURE"] = True
    response = _register(client)

    assert response.status_code == 201
    assert response.json["user"] == {
        "id": 1,
        "fullName": "Taylor Customer",
        "email": "taylor@example.com",
        "role": "CUSTOMER",
    }
    assert "password" not in response.json

    access_cookie = next(
        cookie
        for cookie in response.headers.getlist("Set-Cookie")
        if cookie.startswith("access_token_cookie=")
    )
    assert "HttpOnly" in access_cookie
    assert "SameSite=Lax" in access_cookie
    assert "Secure" in access_cookie
    assert "Path=/" in access_cookie
    assert "Max-Age=900" in access_cookie

    refresh_cookie = next(
        cookie
        for cookie in response.headers.getlist("Set-Cookie")
        if cookie.startswith("refresh_token_cookie=")
    )
    assert "HttpOnly" in refresh_cookie
    assert "Secure" in refresh_cookie
    assert "Path=/api/auth" in refresh_cookie
    assert "Max-Age=604800" in refresh_cookie

    refresh_csrf_cookie = next(
        cookie
        for cookie in response.headers.getlist("Set-Cookie")
        if cookie.startswith("csrf_refresh_token=")
    )
    assert "Path=/" in refresh_csrf_cookie
    assert response.headers["Cache-Control"] == "no-store"


def test_registration_cannot_assign_a_privileged_role(client):
    response = _register(client, role="RIDER")

    assert response.status_code == 201
    assert response.json["user"]["role"] == "CUSTOMER"


def test_registration_rejects_invalid_input(client):
    response = _register(client, password="short")

    assert response.status_code == 400
    assert "Password" in response.json["error"]


def test_registration_rejects_duplicate_email_case_insensitively(client):
    assert _register(client).status_code == 201

    response = _register(client, email="TAYLOR@EXAMPLE.COM")

    assert response.status_code == 409


def test_login_supports_all_provisioned_roles(client, app):
    with app.app_context():
        for role in ("CUSTOMER", "RESTAURANT", "RIDER"):
            user = User(
                full_name=f"Test {role}",
                email=f"{role.lower()}@example.com",
                password_hash=generate_password_hash("correct-horse-7"),
                role=role,
            )
            db.session.add(user)
        db.session.commit()

    for role in ("CUSTOMER", "RESTAURANT", "RIDER"):
        response = client.post(
            "/api/auth/login",
            json={
                "email": f"{role.lower()}@example.com",
                "password": "correct-horse-7",
            },
        )

        assert response.status_code == 200
        assert response.json["user"]["role"] == role


def test_login_rejects_wrong_password(client):
    assert _register(client).status_code == 201

    response = client.post(
        "/api/auth/login",
        json={"email": "taylor@example.com", "password": "incorrect-password"},
    )

    assert response.status_code == 401
    assert response.json["error"] == "Invalid email or password."


def test_login_rejects_inactive_accounts(client, app):
    with app.app_context():
        db.session.add(
            User(
                full_name="Inactive Customer",
                email="inactive@example.com",
                password_hash=generate_password_hash("correct-horse-7"),
                role="CUSTOMER",
                is_active=False,
            )
        )
        db.session.commit()

    response = client.post(
        "/api/auth/login",
        json={"email": "inactive@example.com", "password": "correct-horse-7"},
    )

    assert response.status_code == 401


def test_registration_stores_a_password_hash(client, app):
    assert _register(client).status_code == 201

    with app.app_context():
        user = db.session.execute(
            db.select(User).where(User.email == "taylor@example.com")
        ).scalar_one()

    assert user.password_hash != "correct-horse-7"
    assert check_password_hash(user.password_hash, "correct-horse-7")


def test_session_restoration_and_refresh_are_csrf_protected(client):
    assert _register(client).status_code == 201
    client.delete_cookie("access_token_cookie", path="/")

    response = client.get("/api/auth/me")
    assert response.status_code == 401

    csrf_cookie = client.get_cookie("csrf_refresh_token")
    assert csrf_cookie is not None
    blocked_refresh = client.post("/api/auth/refresh")
    assert blocked_refresh.status_code == 401

    refreshed = client.post(
        "/api/auth/refresh",
        headers={"X-CSRF-TOKEN": csrf_cookie.value},
    )
    assert refreshed.status_code == 200
    assert refreshed.json["user"]["role"] == "CUSTOMER"
    assert client.get("/api/auth/me").status_code == 200


def test_logout_requires_csrf_and_clears_session(client):
    assert _register(client).status_code == 201

    blocked_logout = client.post("/api/auth/logout")
    assert blocked_logout.status_code == 401

    response = client.post(
        "/api/auth/logout",
        headers=_csrf_header(client),
    )
    assert response.status_code == 200
    assert response.json == {"message": "Logged out."}
    assert client.get("/api/auth/me").status_code == 401
