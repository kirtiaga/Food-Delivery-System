import pytest
from werkzeug.security import generate_password_hash

from backend.app.extensions import db
from backend.app.models import User

CUSTOMER_TAB = "a" * 32
RESTAURANT_TAB = "b" * 32
EMPTY_TAB = "c" * 32


@pytest.fixture
def accounts(app):
    with app.app_context():
        for role in ("CUSTOMER", "RESTAURANT"):
            db.session.add(
                User(
                    full_name=f"Test {role}",
                    email=f"{role.lower()}@example.com",
                    password_hash=generate_password_hash("correct-horse-7"),
                    role=role,
                )
            )
        db.session.commit()


def tab_url(tab, path):
    return f"/api/tabs/{tab}{path}"


def sign_in(client, tab, role):
    path = "/auth/login"
    return client.post(
        tab_url(tab, path) if tab else f"/api{path}",
        json={"email": f"{role.lower()}@example.com", "password": "correct-horse-7"},
    )


def csrf(client, tab, kind="access"):
    name = f"csrf_{kind}_token"
    cookie = client.get_cookie(f"{name}_{tab}" if tab else name)
    assert cookie is not None
    return {"X-CSRF-TOKEN": cookie.value}


def role(client, tab):
    response = client.get(tab_url(tab, "/auth/me"))
    return response.json["user"]["role"] if response.status_code == 200 else response.status_code


def test_tabs_keep_independent_sessions_through_refresh_and_logout(client, accounts):
    customer = sign_in(client, CUSTOMER_TAB, "CUSTOMER")
    restaurant = sign_in(client, RESTAURANT_TAB, "RESTAURANT")
    assert customer.status_code == restaurant.status_code == 200

    access = next(
        header
        for header in customer.headers.getlist("Set-Cookie")
        if header.startswith(f"access_token_cookie_{CUSTOMER_TAB}=")
    )
    assert "HttpOnly" in access
    assert "SameSite=Lax" in access
    assert f"Path=/api/tabs/{CUSTOMER_TAB}" in access
    assert client.get_cookie("access_token_cookie") is None

    assert role(client, CUSTOMER_TAB) == "CUSTOMER"
    assert role(client, RESTAURANT_TAB) == "RESTAURANT"
    assert role(client, EMPTY_TAB) == 401

    refreshed = client.post(
        tab_url(CUSTOMER_TAB, "/auth/refresh"),
        headers=csrf(client, CUSTOMER_TAB, "refresh"),
    )
    assert refreshed.status_code == 200
    assert role(client, CUSTOMER_TAB) == "CUSTOMER"
    assert role(client, RESTAURANT_TAB) == "RESTAURANT"

    logout = client.post(
        tab_url(CUSTOMER_TAB, "/auth/logout"),
        headers=csrf(client, CUSTOMER_TAB),
    )
    assert logout.status_code == 200
    assert role(client, CUSTOMER_TAB) == 401
    assert role(client, RESTAURANT_TAB) == "RESTAURANT"


def test_tab_logout_requires_its_own_csrf_token(client, accounts):
    sign_in(client, CUSTOMER_TAB, "CUSTOMER")
    sign_in(client, RESTAURANT_TAB, "RESTAURANT")

    response = client.post(
        tab_url(CUSTOMER_TAB, "/auth/logout"),
        headers=csrf(client, RESTAURANT_TAB),
    )
    assert response.status_code == 401
    assert role(client, CUSTOMER_TAB) == "CUSTOMER"
    assert role(client, RESTAURANT_TAB) == "RESTAURANT"


def test_new_tab_does_not_inherit_legacy_session_and_migration_preserves_it(client, accounts):
    assert sign_in(client, None, "CUSTOMER").status_code == 200
    assert role(client, EMPTY_TAB) == 401

    rejected = client.post(
        "/api/auth/migrate-tab",
        headers={"X-Auth-Tab": CUSTOMER_TAB, "X-CSRF-TOKEN": "wrong"},
    )
    assert rejected.status_code == 401

    migrated = client.post(
        "/api/auth/migrate-tab",
        headers={"X-Auth-Tab": CUSTOMER_TAB, **csrf(client, None)},
    )
    assert migrated.status_code == 200
    assert role(client, CUSTOMER_TAB) == "CUSTOMER"
    assert client.get_cookie("access_token_cookie") is None
    assert role(client, EMPTY_TAB) == 401

    refreshed = client.post(
        tab_url(CUSTOMER_TAB, "/auth/refresh"),
        headers=csrf(client, CUSTOMER_TAB, "refresh"),
    )
    assert refreshed.status_code == 200


def test_invalid_tab_identifier_is_rejected(client):
    response = client.get("/api/tabs/invalid/auth/me")
    assert response.status_code == 400
