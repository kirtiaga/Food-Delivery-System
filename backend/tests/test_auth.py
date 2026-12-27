import hashlib
from datetime import UTC, datetime, timedelta

import pytest
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_csrf_token,
)
from werkzeug.security import check_password_hash, generate_password_hash

from backend.app import auth
from backend.app.auth import _rotation_grace_key
from backend.app.extensions import db
from backend.app.models import (
    AuthRateLimit,
    City,
    Restaurant,
    RestaurantUser,
    RevokedJWT,
    RiderProfile,
    User,
)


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


def _create_city(app, *, is_active=True):
    with app.app_context():
        city = City(
            name="Bengaluru",
            state_province="Karnataka",
            country_code="IN",
            is_active=is_active,
        )
        db.session.add(city)
        db.session.commit()
        return city.id


def _create_admin(app):
    with app.app_context():
        admin = User(
            full_name="Test Admin",
            email="admin@example.com",
            password_hash=generate_password_hash("admin-password-123"),
            role="ADMIN",
            is_active=True,
            approval_status="APPROVED",
        )
        db.session.add(admin)
        db.session.commit()
        return admin.id


def _restaurant_application_payload(**overrides):
    payload = {
        "role": "RESTAURANT",
        "fullName": "Restaurant Owner",
        "email": "owner@example.com",
        "password": "correct-horse-7",
        "phone": "+919876543210",
        "restaurantName": "Tasty Corner",
        "city": "bengaluru",
        "stateProvince": "karnataka",
        "addressText": "12 Sample Road",
    }
    payload.update(overrides)
    return payload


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


def test_public_registration_cannot_create_an_admin(client):
    response = _register(client, role="ADMIN")

    assert response.status_code == 400
    assert "Choose Customer" in response.json["error"]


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
        for role in ("CUSTOMER", "RESTAURANT", "RIDER", "ADMIN"):
            user = User(
                full_name=f"Test {role}",
                email=f"{role.lower()}@example.com",
                password_hash=generate_password_hash("correct-horse-7"),
                role=role,
            )
            db.session.add(user)
        db.session.commit()

    for role in ("CUSTOMER", "RESTAURANT", "RIDER", "ADMIN"):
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


def test_rider_registration_creates_a_pending_unavailable_profile(client, app):
    response = _register(
        client,
        role="RIDER",
        vehicleType="MOTORCYCLE",
    )

    assert response.status_code == 202
    assert response.json["status"] == "PENDING"
    assert response.json["role"] == "RIDER"
    assert "Set-Cookie" not in response.headers

    with app.app_context():
        user = db.session.execute(
            db.select(User).where(User.email == "taylor@example.com")
        ).scalar_one()
        rider = db.session.get(RiderProfile, user.id)
        assert user.is_active is False
        assert user.approval_status == "PENDING"
        assert rider.vehicle_type == "MOTORCYCLE"
        assert rider.is_available is False


def test_pending_rider_can_log_in_only_for_verification(client):
    assert _register(client, role="RIDER", vehicleType="BICYCLE").status_code == 202

    response = client.post(
        "/api/auth/login",
        json={"email": "taylor@example.com", "password": "correct-horse-7"},
    )

    assert response.status_code == 200
    assert response.json["user"]["approvalStatus"] == "PENDING"
    assert client.get("/api/verification").status_code == 200
    assert client.get("/api/trips/available").status_code == 403


def test_restaurant_registration_creates_pending_inactive_restaurant(client, app):
    _create_city(app)

    response = client.post(
        "/api/auth/register",
        json=_restaurant_application_payload(),
    )

    assert response.status_code == 202
    with app.app_context():
        user = db.session.execute(
            db.select(User).where(User.email == "owner@example.com")
        ).scalar_one()
        restaurant_user = db.session.execute(
            db.select(RestaurantUser).where(RestaurantUser.user_id == user.id)
        ).scalar_one()
        restaurant = db.session.get(Restaurant, restaurant_user.restaurant_id)
        city = db.session.get(City, restaurant.city_id)
        assert user.role == "RESTAURANT"
        assert user.approval_status == "PENDING"
        assert user.is_active is False
        assert restaurant.is_active is False
        assert city.name == "Bengaluru"
        assert restaurant_user.staff_role == "OWNER"


def test_restaurant_registration_creates_new_indian_city(client, app):
    response = client.post(
        "/api/auth/register",
        json=_restaurant_application_payload(city="Mysuru", stateProvince="Karnataka"),
    )

    assert response.status_code == 202
    with app.app_context():
        city = db.session.execute(
            db.select(City).where(
                City.name == "Mysuru",
                City.state_province == "Karnataka",
                City.country_code == "IN",
            )
        ).scalar_one()
        assert city.is_active is False


def test_restaurant_application_can_use_inactive_city_until_approval(client, app):
    _create_city(app, is_active=False)

    response = client.post(
        "/api/auth/register",
        json=_restaurant_application_payload(),
    )

    assert response.status_code == 202
    with app.app_context():
        city = db.session.execute(db.select(City).where(City.name == "Bengaluru")).scalar_one()
        assert city.is_active is False


def test_restaurant_registration_requires_city_and_state(client):
    response = client.post(
        "/api/auth/register",
        json=_restaurant_application_payload(stateProvince=""),
    )

    assert response.status_code == 400
    assert "State or province" in response.json["error"]


def test_failed_restaurant_application_does_not_create_a_city(client, app):
    assert _register(client).status_code == 201

    response = client.post(
        "/api/auth/register",
        json=_restaurant_application_payload(
            email="taylor@example.com",
            city="Unregistered City",
            stateProvince="Test State",
        ),
    )

    assert response.status_code == 409
    with app.app_context():
        city = db.session.execute(
            db.select(City).where(
                City.name == "Unregistered City",
                City.state_province == "Test State",
            )
        ).scalar_one_or_none()
        assert city is None


def test_admin_can_approve_restaurant_and_activate_its_profile(client, app):
    _create_city(app)
    admin_id = _create_admin(app)
    pending = client.post(
        "/api/auth/register",
        json=_restaurant_application_payload(),
    )
    assert pending.status_code == 202
    with app.app_context():
        pending_user = db.session.execute(
            db.select(User).where(User.email == "owner@example.com")
        ).scalar_one()
        pending_id = pending_user.id

    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "admin-password-123"},
    )
    assert admin_login.status_code == 200
    csrf = _csrf_header(client)
    applications = client.get("/api/auth/applications")
    assert applications.status_code == 200
    restaurant_details = applications.json["applications"][0]["restaurant"]
    assert restaurant_details["name"] == "Tasty Corner"
    assert set(restaurant_details) == {
        "id",
        "name",
        "address",
        "city",
        "stateProvince",
        "countryCode",
        "isActive",
    }
    detail = client.get(f"/api/auth/applications/{pending_id}")
    assert detail.status_code == 200
    assert detail.json["application"]["restaurant"] == restaurant_details

    response = client.post(
        f"/api/auth/applications/{pending_id}/decision",
        json={"decision": "APPROVE"},
        headers=csrf,
    )

    assert response.status_code == 200
    with app.app_context():
        user = db.session.get(User, response.json["user"]["id"])
        assert user.approval_status == "APPROVED"
        assert user.is_active is True
        association = db.session.execute(
            db.select(RestaurantUser).where(RestaurantUser.user_id == user.id)
        ).scalar_one()
        restaurant = db.session.get(Restaurant, association.restaurant_id)
        assert restaurant.is_active is True
        city = db.session.get(City, restaurant.city_id)
        assert city.is_active is True
        admin = db.session.get(User, admin_id)
        assert admin.role == "ADMIN"

    owner_login = client.post(
        "/api/auth/login",
        json={"email": "owner@example.com", "password": "correct-horse-7"},
    )
    assert owner_login.status_code == 200
    assert owner_login.json["user"]["role"] == "RESTAURANT"


def test_admin_can_reject_a_rider_application(client, app):
    _create_admin(app)
    assert _register(client, role="RIDER", vehicleType="SCOOTER").status_code == 202
    with app.app_context():
        pending_user = db.session.execute(
            db.select(User).where(User.email == "taylor@example.com")
        ).scalar_one()
        pending_id = pending_user.id

    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "admin-password-123"},
    )
    assert admin_login.status_code == 200
    response = client.post(
        f"/api/auth/applications/{pending_id}/decision",
        json={"decision": "REJECT"},
        headers=_csrf_header(client),
    )

    assert response.status_code == 200
    with app.app_context():
        user = db.session.get(User, pending_id)
        rider = db.session.get(RiderProfile, pending_id)
        assert user.approval_status == "REJECTED"
        assert user.is_active is False
        assert rider.is_available is False

    login = client.post(
        "/api/auth/login",
        json={"email": "taylor@example.com", "password": "correct-horse-7"},
    )
    assert login.status_code == 200
    assert login.json["user"]["approvalStatus"] == "REJECTED"
    assert client.get("/api/verification").json["status"] == "REJECTED"
    assert client.get("/api/trips/available").status_code == 403


def test_non_admin_cannot_review_applications(client):
    assert _register(client).status_code == 201

    response = client.get("/api/auth/applications")

    assert response.status_code == 403


def test_admin_cli_provisions_a_hashed_admin_password(app):
    result = app.test_cli_runner().invoke(
        args=["create-admin"],
        input=(
            "First Admin\nfirst-admin@example.com\n"
            "safe-admin-password-123\nsafe-admin-password-123\n"
        ),
    )

    assert result.exit_code == 0
    assert "safe-admin-password-123" not in result.output
    with app.app_context():
        admin = db.session.execute(
            db.select(User).where(User.email == "first-admin@example.com")
        ).scalar_one()
        assert admin.role == "ADMIN"
        assert check_password_hash(admin.password_hash, "safe-admin-password-123")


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


def test_refresh_rotates_the_token_and_rejects_replay(client, app):
    assert _register(client).status_code == 201
    original_refresh = client.get_cookie("refresh_token_cookie", path="/api/auth")
    original_csrf = client.get_cookie("csrf_refresh_token")
    assert original_refresh is not None
    assert original_csrf is not None
    with app.app_context():
        original_jti = decode_token(original_refresh.value)["jti"]

    rotated = client.post(
        "/api/auth/refresh",
        headers={"X-CSRF-TOKEN": original_csrf.value},
    )

    assert rotated.status_code == 200
    replacement_refresh = client.get_cookie("refresh_token_cookie", path="/api/auth")
    replacement_csrf = client.get_cookie("csrf_refresh_token")
    assert replacement_refresh is not None
    assert replacement_csrf is not None
    assert replacement_refresh.value != original_refresh.value
    with app.app_context():
        assert db.session.get(RevokedJWT, original_jti) is not None

    assert (
        client.post(
            "/api/auth/refresh",
            headers={"X-CSRF-TOKEN": replacement_csrf.value},
        ).status_code
        == 200
    )

    client.set_cookie("refresh_token_cookie", original_refresh.value, path="/api/auth")
    client.set_cookie("csrf_refresh_token", original_csrf.value)
    replayed = client.post(
        "/api/auth/refresh",
        headers={"X-CSRF-TOKEN": original_csrf.value},
    )

    assert replayed.status_code == 401
    assert "Set-Cookie" not in replayed.headers
    assert client.get_cookie("access_token_cookie") is not None
    assert (
        client.get_cookie("refresh_token_cookie", path="/api/auth").value == original_refresh.value
    )


def _session_cookies(client):
    return {
        "access": client.get_cookie("access_token_cookie").value,
        "refresh": client.get_cookie("refresh_token_cookie", path="/api/auth").value,
        "access_csrf": client.get_cookie("csrf_access_token").value,
        "refresh_csrf": client.get_cookie("csrf_refresh_token").value,
    }


def _restore_session(client, cookies):
    client.set_cookie("access_token_cookie", cookies["access"], path="/")
    client.set_cookie("refresh_token_cookie", cookies["refresh"], path="/api/auth")
    client.set_cookie("csrf_access_token", cookies["access_csrf"], path="/")
    client.set_cookie("csrf_refresh_token", cookies["refresh_csrf"], path="/")


def _refresh(client):
    return client.post("/api/auth/refresh", headers=_csrf_header(client, "csrf_refresh_token"))


def _expire_rotation_grace(app, refresh_token):
    with app.app_context():
        jti = decode_token(refresh_token)["jti"]
        grace = db.session.get(RevokedJWT, _rotation_grace_key(jti))
        assert grace is not None
        grace.expires_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=1)
        db.session.commit()


def test_duplicate_refresh_within_grace_preserves_replacement_session(client):
    assert _register(client).status_code == 201
    original = _session_cookies(client)
    assert _refresh(client).status_code == 200
    replacement = _session_cookies(client)

    _restore_session(client, original)
    duplicate = _refresh(client)

    assert duplicate.status_code == 401
    assert duplicate.json["code"] == "refresh_reused"
    assert "Set-Cookie" not in duplicate.headers

    _restore_session(client, replacement)
    assert client.get("/api/auth/me").status_code == 200
    assert _refresh(client).status_code == 200


@pytest.mark.parametrize("grace_expired", [False, True])
def test_refresh_commit_conflict_handles_concurrent_rotation(
    client, app, monkeypatch, grace_expired
):
    assert _register(client).status_code == 201
    original = _session_cookies(client)
    assert _refresh(client).status_code == 200
    replacement = _session_cookies(client)
    if grace_expired:
        _expire_rotation_grace(app, original["refresh"])

    _restore_session(client, original)
    with monkeypatch.context() as patch:
        patch.setattr("backend.app.is_token_revoked", lambda claims: False)
        conflict = _refresh(client)

    assert conflict.status_code == 401
    assert conflict.json["error"] == "The refresh token is no longer valid."
    assert "Set-Cookie" not in conflict.headers
    assert (conflict.json.get("code") == "refresh_reused") is (not grace_expired)

    _restore_session(client, replacement)
    assert client.get("/api/auth/me").status_code == (401 if grace_expired else 200)
    assert _refresh(client).status_code == (401 if grace_expired else 200)


def test_refresh_replay_after_grace_revokes_only_its_session_family(client, app):
    assert _register(client).status_code == 201
    original = _session_cookies(client)
    other_client = app.test_client()
    assert (
        other_client.post(
            "/api/auth/login",
            json={"email": "taylor@example.com", "password": "correct-horse-7"},
        ).status_code
        == 200
    )
    assert _refresh(client).status_code == 200
    replacement = _session_cookies(client)
    _expire_rotation_grace(app, original["refresh"])

    _restore_session(client, original)
    missing_csrf = client.post("/api/auth/refresh")
    assert missing_csrf.status_code == 401
    _restore_session(client, replacement)
    assert client.get("/api/auth/me").status_code == 200

    _restore_session(client, original)
    replay = _refresh(client)
    assert replay.status_code == 401
    assert "Set-Cookie" not in replay.headers

    _restore_session(client, replacement)
    assert client.get("/api/auth/me").status_code == 401
    assert _refresh(client).status_code == 401
    assert other_client.get("/api/auth/me").status_code == 200
    assert _refresh(other_client).status_code == 200


def test_logout_with_older_access_token_revokes_rotated_session(client):
    assert _register(client).status_code == 201
    original = _session_cookies(client)
    assert _refresh(client).status_code == 200
    replacement = _session_cookies(client)

    client.set_cookie("access_token_cookie", original["access"], path="/")
    client.set_cookie("csrf_access_token", original["access_csrf"], path="/")
    client.delete_cookie("refresh_token_cookie", path="/api/auth")
    logout = client.post("/api/auth/logout", headers=_csrf_header(client))
    assert logout.status_code == 200
    assert client.get_cookie("access_token_cookie") is None

    _restore_session(client, replacement)
    assert client.get("/api/auth/me").status_code == 401
    assert _refresh(client).status_code == 401


def test_refresh_does_not_extend_absolute_session_lifetime(client, app):
    assert _register(client).status_code == 201
    initial = _session_cookies(client)
    with app.app_context():
        initial_claims = decode_token(initial["refresh"])
    assert _refresh(client).status_code == 200

    with app.app_context():
        refreshed = decode_token(_session_cookies(client)["refresh"])
        assert refreshed["sid"] == initial_claims["sid"]
        assert refreshed["session_exp"] == initial_claims["session_exp"]
        assert refreshed["exp"] == initial_claims["session_exp"]

        session_end = int(datetime.now(UTC).timestamp()) + 60
        claims = {"sid": initial_claims["sid"], "session_exp": session_end}
        near_end = create_refresh_token(identity="1", additional_claims=claims)
        csrf = get_csrf_token(near_end)

    client.set_cookie("refresh_token_cookie", near_end, path="/api/auth")
    client.set_cookie("csrf_refresh_token", csrf, path="/")
    response = _refresh(client)
    assert response.status_code == 200
    with app.app_context():
        cookies = _session_cookies(client)
        assert decode_token(cookies["access"])["exp"] == session_end
        assert decode_token(cookies["refresh"])["exp"] == session_end

        expired_session = {
            "sid": initial_claims["sid"],
            "session_exp": int(datetime.now(UTC).timestamp()) - 1,
        }
        expired_access = create_access_token(identity="1", additional_claims=expired_session)
        expired_refresh = create_refresh_token(identity="1", additional_claims=expired_session)
        expired_csrf = get_csrf_token(expired_refresh)

    client.set_cookie("access_token_cookie", expired_access, path="/")
    client.set_cookie("refresh_token_cookie", expired_refresh, path="/api/auth")
    client.set_cookie("csrf_refresh_token", expired_csrf, path="/")
    assert client.get("/api/auth/me").status_code == 401
    assert _refresh(client).status_code == 401


def test_tokens_without_session_family_require_new_login(client, app):
    assert _register(client).status_code == 201
    with app.app_context():
        access = create_access_token(identity="1")
        refresh = create_refresh_token(identity="1")
        csrf = get_csrf_token(refresh)
    client.set_cookie("access_token_cookie", access, path="/")
    client.set_cookie("refresh_token_cookie", refresh, path="/api/auth")
    client.set_cookie("csrf_refresh_token", csrf, path="/")

    assert client.get("/api/auth/me").status_code == 401
    assert _refresh(client).status_code == 401


def test_logout_requires_csrf_and_clears_session(client):
    assert _register(client).status_code == 201

    blocked_logout = client.post("/api/auth/logout")
    assert blocked_logout.status_code == 401

    access_cookie = client.get_cookie("access_token_cookie")
    refresh_cookie = client.get_cookie("refresh_token_cookie", path="/api/auth")
    access_csrf = client.get_cookie("csrf_access_token")
    refresh_csrf = client.get_cookie("csrf_refresh_token")
    response = client.post(
        "/api/auth/logout",
        headers=_csrf_header(client),
    )
    assert response.status_code == 200
    assert response.json == {"message": "Logged out."}
    assert client.get("/api/auth/me").status_code == 401

    # Restore the stolen session cookies to confirm server-side revocation.
    client.set_cookie("access_token_cookie", access_cookie.value)
    client.set_cookie("refresh_token_cookie", refresh_cookie.value, path="/api/auth")
    client.set_cookie("csrf_access_token", access_csrf.value)
    client.set_cookie("csrf_refresh_token", refresh_csrf.value)
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.post(
            "/api/auth/refresh",
            headers={"X-CSRF-TOKEN": refresh_csrf.value},
        ).status_code
        == 401
    )


def test_expired_access_cookie_can_logout_with_valid_csrf(client):
    assert _register(client).status_code == 201
    csrf = _csrf_header(client)
    refresh_cookie = client.get_cookie("refresh_token_cookie", path="/api/auth")
    refresh_csrf = client.get_cookie("csrf_refresh_token")
    client.set_cookie("access_token_cookie", "expired-access-token")

    response = client.post("/api/auth/logout", headers=csrf)

    assert response.status_code == 200
    assert response.json == {"message": "Logged out."}
    client.set_cookie("refresh_token_cookie", refresh_cookie.value, path="/api/auth")
    client.set_cookie("csrf_refresh_token", refresh_csrf.value)
    assert (
        client.post(
            "/api/auth/refresh",
            headers={"X-CSRF-TOKEN": refresh_csrf.value},
        ).status_code
        == 401
    )


def test_expired_revoked_jwts_can_be_purged(app):
    with app.app_context():
        db.session.add_all(
            [
                RevokedJWT(jti="expired-jti", expires_at=datetime(2020, 1, 1)),
                RevokedJWT(jti="active-jti", expires_at=datetime(2099, 1, 1)),
            ]
        )
        db.session.commit()

    result = app.test_cli_runner().invoke(args=["purge-expired-revoked-jwts"])

    assert result.exit_code == 0
    assert "Purged 1 expired JWT revocation records." in result.output
    with app.app_context():
        assert db.session.get(RevokedJWT, "expired-jti") is None
        assert db.session.get(RevokedJWT, "active-jti") is not None


def test_login_is_rate_limited_with_retry_after(client):
    client.application.config["AUTH_RATE_LIMITS"] = {"login": (2, 60), "register": (10, 3600)}
    for _ in range(2):
        assert (
            client.post(
                "/api/auth/login",
                json={"email": "missing@example.com", "password": "incorrect"},
            ).status_code
            == 401
        )

    limited = client.post(
        "/api/auth/login",
        json={"email": "missing@example.com", "password": "incorrect"},
    )

    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) > 0


VALID_LOGIN = {"email": "taylor@example.com", "password": "correct-horse-7"}
INVALID_LOGIN = {"email": "taylor@example.com", "password": "incorrect-password"}


def test_repeated_successful_logins_and_logouts_are_not_rate_limited(client):
    assert _register(client).status_code == 201

    for _ in range(7):
        assert client.post("/api/auth/login", json=VALID_LOGIN).status_code == 200
        assert client.post("/api/auth/logout", headers=_csrf_header(client)).status_code == 200

    assert client.post("/api/auth/login", json=INVALID_LOGIN).status_code == 401


def test_successful_login_preserves_previous_failed_attempts(client):
    assert _register(client).status_code == 201

    for _ in range(4):
        assert client.post("/api/auth/login", json=INVALID_LOGIN).status_code == 401
        assert client.post("/api/auth/login", json=VALID_LOGIN).status_code == 200

    assert client.post("/api/auth/login", json=INVALID_LOGIN).status_code == 401
    for payload in (INVALID_LOGIN, VALID_LOGIN):
        limited = client.post("/api/auth/login", json=payload)
        assert limited.status_code == 429
        assert int(limited.headers["Retry-After"]) > 0


def test_failed_login_limit_resets_after_window_expires(client, app):
    assert _register(client).status_code == 201
    for _ in range(5):
        assert client.post("/api/auth/login", json=INVALID_LOGIN).status_code == 401
    assert client.post("/api/auth/login", json=VALID_LOGIN).status_code == 429

    with app.app_context():
        entry = db.session.execute(db.select(AuthRateLimit)).scalars().all()
        for item in entry:
            item.window_started_at -= timedelta(seconds=901)
        db.session.commit()

    assert client.post("/api/auth/login", json=VALID_LOGIN).status_code == 200
    for _ in range(5):
        assert client.post("/api/auth/login", json=INVALID_LOGIN).status_code == 401
    assert client.post("/api/auth/login", json=VALID_LOGIN).status_code == 429


def test_successful_login_does_not_change_a_newer_rate_limit_window(client, app, monkeypatch):
    assert _register(client).status_code == 201
    original_check = auth.check_password_hash
    key = hashlib.sha256(b"login:127.0.0.1").hexdigest()

    def check_after_new_window(password_hash, password):
        entry = db.session.get(AuthRateLimit, key, populate_existing=True)
        assert entry is not None
        entry.window_started_at += timedelta(seconds=1)
        entry.request_count = 3
        db.session.commit()
        return original_check(password_hash, password)

    monkeypatch.setattr(auth, "check_password_hash", check_after_new_window)
    assert client.post("/api/auth/login", json=VALID_LOGIN).status_code == 200

    with app.app_context():
        entry = db.session.get(AuthRateLimit, key)
        assert entry is not None
        assert entry.request_count == 3


def test_registration_remains_rate_limited_after_successful_requests(client):
    client.application.config["AUTH_RATE_LIMITS"] = {"login": (5, 900), "register": (1, 3600)}
    assert _register(client).status_code == 201
    assert _register(client, email="second@example.com", phone="+15557654321").status_code == 429


def test_rejected_rider_can_reapply(client, app):
    admin_id = _create_admin(app)
    assert _register(client, role="RIDER", vehicleType="SCOOTER").status_code == 202
    with app.app_context():
        user_id = (
            db.session.execute(db.select(User).where(User.email == "taylor@example.com"))
            .scalar_one()
            .id
        )

    assert (
        client.post(
            "/api/auth/login",
            json={"email": "admin@example.com", "password": "admin-password-123"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/auth/applications/{user_id}/decision",
            json={"decision": "REJECT"},
            headers=_csrf_header(client),
        ).status_code
        == 200
    )

    reapplied = _register(
        client,
        role="RIDER",
        vehicleType="BICYCLE",
        fullName="Taylor Reapplicant",
        password="correct-horse-7",
    )

    assert reapplied.status_code == 202
    with app.app_context():
        user = db.session.get(User, user_id)
        rider = db.session.get(RiderProfile, user_id)
        assert user.approval_status == "PENDING"
        assert user.is_active is False
        assert user.full_name == "Taylor Reapplicant"
        assert check_password_hash(user.password_hash, "correct-horse-7")
        assert rider.vehicle_type == "BICYCLE"
        assert rider.is_available is False
        assert db.session.get(User, admin_id) is not None
