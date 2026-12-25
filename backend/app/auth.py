import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from typing import Any

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
    set_access_cookies,
    set_refresh_cookies,
    unset_jwt_cookies,
)
from flask_jwt_extended.exceptions import JWTDecodeError
from jwt.exceptions import InvalidTokenError
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from .city_services import get_or_create_city
from .extensions import db
from .models import AuthRateLimit, City, Restaurant, RestaurantUser, RevokedJWT, RiderProfile, User
from .validation import is_valid_email

auth_blueprint = Blueprint("auth", __name__)
PUBLIC_ROLES = {"CUSTOMER", "RESTAURANT", "RIDER"}
PENDING_ROLES = {"RESTAURANT", "RIDER"}
VEHICLE_TYPES = {"BICYCLE", "MOTORCYCLE", "SCOOTER"}
FULL_NAME_MAX_LENGTH = 120
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128
PHONE_MAX_LENGTH = 20
RESTAURANT_NAME_MAX_LENGTH = 150
ADDRESS_MAX_LENGTH = 500
CITY_NAME_MAX_LENGTH = 100
STATE_PROVINCE_MAX_LENGTH = 100
AUTH_RATE_LIMITS = {"login": (5, 900), "register": (10, 3600)}


def _auth_rate_limit(endpoint: str):
    limit, window_seconds = current_app.config.get("AUTH_RATE_LIMITS", AUTH_RATE_LIMITS)[endpoint]
    now = datetime.now(UTC).replace(tzinfo=None)
    client_address = request.remote_addr or "unknown"
    key = hashlib.sha256(f"{endpoint}:{client_address}".encode()).hexdigest()
    window_start = now - timedelta(seconds=window_seconds)

    for attempt in range(2):
        try:
            entry = db.session.execute(
                db.select(AuthRateLimit)
                .where(AuthRateLimit.key == key)
                .with_for_update()
                .with_hint(AuthRateLimit, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
            ).scalar_one_or_none()
            if entry is None:
                db.session.add(
                    AuthRateLimit(
                        key=key,
                        window_started_at=now,
                        request_count=1,
                    )
                )
                db.session.commit()
                return None

            if entry.window_started_at <= window_start:
                entry.window_started_at = now
                entry.request_count = 1
            elif entry.request_count >= limit:
                retry_after = max(
                    1,
                    int(
                        (
                            entry.window_started_at + timedelta(seconds=window_seconds) - now
                        ).total_seconds()
                    ),
                )
                db.session.rollback()
                response = jsonify(error="Too many attempts. Please try again later.")
                response.headers["Retry-After"] = str(retry_after)
                return response, 429
            else:
                entry.request_count += 1
            db.session.commit()
            return None
        except IntegrityError:
            db.session.rollback()
            if attempt == 1:
                response = jsonify(error="Too many attempts. Please try again later.")
                response.headers["Retry-After"] = str(window_seconds)
                return response, 429
    return None


@auth_blueprint.after_request
def prevent_auth_response_caching(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def _json_object() -> dict[str, Any] | None:
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


def _text_field(payload: dict[str, Any], key: str, max_length: int) -> str | None:
    value = payload.get(key)
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized if 1 <= len(normalized) <= max_length else None


def _cookie_max_age(config_key: str) -> int:
    expiration = current_app.config[config_key]
    if isinstance(expiration, timedelta):
        return int(expiration.total_seconds())
    return int(expiration)


def _session_response(user: User, status: int = 200):
    response = jsonify({"user": user.to_public_dict()})
    set_access_cookies(
        response,
        create_access_token(identity=str(user.id)),
        max_age=_cookie_max_age("JWT_ACCESS_TOKEN_EXPIRES"),
    )
    set_refresh_cookies(
        response,
        create_refresh_token(identity=str(user.id)),
        max_age=_cookie_max_age("JWT_REFRESH_TOKEN_EXPIRES"),
    )
    return response, status


def current_user_from_token() -> User | None:
    identity = get_jwt_identity()
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        return None

    user = db.session.get(User, user_id)
    return (
        user if user is not None and user.is_active and user.approval_status == "APPROVED" else None
    )


def _revoked_jwt_from_claims(claims: dict[str, Any]) -> RevokedJWT | None:
    jti = claims.get("jti")
    expires_at = claims.get("exp")
    if (
        not isinstance(jti, str)
        or not jti
        or not isinstance(expires_at, (int, float))
        or isinstance(expires_at, bool)
    ):
        return None
    return RevokedJWT(
        jti=jti,
        expires_at=datetime.fromtimestamp(expires_at, UTC).replace(tzinfo=None),
    )


def _revoked_jwt_from_cookie(raw_token: str | None) -> RevokedJWT | None:
    if not raw_token:
        return None
    try:
        claims = decode_token(raw_token, allow_expired=True)
    except (InvalidTokenError, JWTDecodeError):
        return None
    return _revoked_jwt_from_claims(claims)


def _admin_user() -> User | None:
    user = current_user_from_token()
    return user if user is not None and user.role == "ADMIN" else None


@auth_blueprint.post("/register")
def register():
    rate_limit_error = _auth_rate_limit("register")
    if rate_limit_error is not None:
        return rate_limit_error
    payload = _json_object()
    if payload is None:
        return jsonify(error="A JSON object is required."), 400

    email = payload.get("email")
    password = payload.get("password")
    phone = payload.get("phone")
    role = payload.get("role", "CUSTOMER")

    normalized_full_name = _text_field(payload, "fullName", FULL_NAME_MAX_LENGTH)
    if normalized_full_name is None:
        return jsonify(error="Full name must be between 1 and 120 characters."), 400
    normalized_email = payload.get("email")
    if not isinstance(normalized_email, str) or not is_valid_email(normalized_email.strip()):
        return jsonify(error="A valid email address is required."), 400
    email = normalized_email
    if (
        not isinstance(password, str)
        or not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH
    ):
        return jsonify(error="Password must be between 8 and 128 characters."), 400
    normalized_phone = phone.strip() if isinstance(phone, str) else None
    if phone is not None and (normalized_phone is None or len(normalized_phone) > PHONE_MAX_LENGTH):
        return jsonify(error="Phone must be 20 characters or fewer."), 400
    if not isinstance(role, str) or role not in PUBLIC_ROLES:
        return jsonify(error="Choose Customer, Restaurant, or Rider registration."), 400
    if role in PENDING_ROLES and (not isinstance(phone, str) or not phone.strip()):
        return jsonify(error="A phone number is required for this application."), 400

    vehicle_type = payload.get("vehicleType")
    if role == "RIDER" and (not isinstance(vehicle_type, str) or vehicle_type not in VEHICLE_TYPES):
        return jsonify(error="Choose a supported rider vehicle type."), 400

    city = None
    restaurant_name = payload.get("restaurantName")
    address_text = payload.get("addressText")
    city_name = payload.get("city")
    state_province = payload.get("stateProvince")
    if role == "RESTAURANT":
        restaurant_name = _text_field(payload, "restaurantName", RESTAURANT_NAME_MAX_LENGTH)
        if restaurant_name is None:
            return jsonify(error="Restaurant name must be between 1 and 150 characters."), 400
        address_text = _text_field(payload, "addressText", ADDRESS_MAX_LENGTH)
        if address_text is None:
            return jsonify(error="Restaurant address must be between 1 and 500 characters."), 400
        city_name = _text_field(payload, "city", CITY_NAME_MAX_LENGTH)
        if city_name is None:
            return jsonify(error="City must be between 1 and 100 characters."), 400
        state_province = _text_field(payload, "stateProvince", STATE_PROVINCE_MAX_LENGTH)
        if state_province is None:
            return jsonify(error="State or province must be between 1 and 100 characters."), 400

    normalized_email = email.strip().lower()
    existing_user = db.session.execute(
        db.select(User)
        .where(User.email == normalized_email)
        .with_for_update()
        .with_hint(User, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    reapplication = (
        existing_user is not None
        and existing_user.role == role
        and existing_user.approval_status == "REJECTED"
        and role in PENDING_ROLES
    )
    if existing_user is not None and not reapplication:
        return jsonify(error="An account with that email or phone already exists."), 409

    pending = role in PENDING_ROLES
    user = (
        existing_user
        if reapplication
        else User(
            full_name=normalized_full_name,
            email=normalized_email,
            phone=normalized_phone or None,
            password_hash=generate_password_hash(password),
            role=role,
            is_active=not pending,
            approval_status="PENDING" if pending else "APPROVED",
        )
    )
    if reapplication:
        user.full_name = normalized_full_name
        user.phone = normalized_phone or None
        user.password_hash = generate_password_hash(password)
        user.is_active = False
        user.approval_status = "PENDING"
    try:
        if role == "RESTAURANT":
            city = get_or_create_city(
                city_name,
                state_province,
                new_city_is_active=False,
                allow_inactive=True,
            )
        if not reapplication:
            db.session.add(user)
        db.session.flush()
        if role == "RIDER":
            rider = db.session.get(RiderProfile, user.id) if reapplication else None
            if rider is None:
                db.session.add(RiderProfile(user_id=user.id, vehicle_type=vehicle_type))
            else:
                rider.vehicle_type = vehicle_type
                rider.is_available = False
        elif role == "RESTAURANT":
            if reapplication:
                association = db.session.execute(
                    db.select(RestaurantUser).where(RestaurantUser.user_id == user.id)
                ).scalar_one_or_none()
                restaurant = (
                    db.session.get(Restaurant, association.restaurant_id)
                    if association is not None
                    else None
                )
            else:
                restaurant = None
            if restaurant is None:
                restaurant = Restaurant(
                    city_id=city.id,
                    name=restaurant_name.strip(),
                    address_text=address_text.strip(),
                    is_active=False,
                )
                db.session.add(restaurant)
                db.session.flush()
                db.session.add(
                    RestaurantUser(
                        restaurant_id=restaurant.id,
                        user_id=user.id,
                        staff_role="OWNER",
                    )
                )
            else:
                restaurant.city_id = city.id
                restaurant.name = restaurant_name.strip()
                restaurant.address_text = address_text.strip()
                restaurant.is_active = False
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return (
            jsonify(error="An account, city, or restaurant with those details already exists."),
            409,
        )

    if pending:
        return (
            jsonify(
                message="Your application was submitted and is awaiting admin approval.",
                status=user.approval_status,
                role=user.role,
            ),
            202,
        )

    return _session_response(user, 201)


@auth_blueprint.post("/login")
def login():
    rate_limit_error = _auth_rate_limit("login")
    if rate_limit_error is not None:
        return rate_limit_error
    payload = _json_object()
    if payload is None:
        return jsonify(error="A JSON object is required."), 400

    email = payload.get("email")
    password = payload.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify(error="Email and password are required."), 400

    normalized_email = email.strip().lower()
    user = db.session.execute(
        db.select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()
    if user is None or not check_password_hash(user.password_hash, password):
        return jsonify(error="Invalid email or password."), 401
    if user.approval_status == "PENDING":
        return jsonify(error="Your application is awaiting admin approval."), 403
    if user.approval_status == "REJECTED":
        return jsonify(error="Your application was not approved."), 403
    if not user.is_active:
        return jsonify(error="Invalid email or password."), 401

    return _session_response(user)


@auth_blueprint.get("/applications")
@jwt_required()
def pending_applications():
    admin = _admin_user()
    if admin is None:
        return jsonify(error="Administrator access is required."), 403

    try:
        limit = min(max(int(request.args.get("limit", 50)), 1), 100)
        offset = max(int(request.args.get("offset", 0)), 0)
    except ValueError:
        return jsonify(error="Limit and offset must be integers."), 400

    user_rows = (
        db.session.execute(
            db.select(User)
            .where(
                User.approval_status == "PENDING",
                User.role.in_(PENDING_ROLES),
            )
            .order_by(User.created_at, User.id)
            .offset(offset)
            .limit(limit + 1)
        )
        .scalars()
        .all()
    )
    has_more = len(user_rows) > limit
    users = user_rows[:limit]
    applications = []
    for user in users:
        application: dict[str, Any] = {
            "user": {**user.to_public_dict(), "phone": user.phone},
            "status": user.approval_status,
        }
        if user.role == "RIDER":
            rider = db.session.get(RiderProfile, user.id)
            application["vehicleType"] = rider.vehicle_type if rider else None
        else:
            restaurant_data = db.session.execute(
                db.select(Restaurant, City)
                .join(RestaurantUser, RestaurantUser.restaurant_id == Restaurant.id)
                .join(City, City.id == Restaurant.city_id)
                .where(RestaurantUser.user_id == user.id)
            ).first()
            if restaurant_data is not None:
                restaurant, city = restaurant_data
                application["restaurant"] = {
                    "id": restaurant.id,
                    "name": restaurant.name,
                    "address": restaurant.address_text,
                    "city": city.name,
                    "stateProvince": city.state_province,
                }
        applications.append(application)

    return jsonify(applications=applications, limit=limit, offset=offset, hasMore=has_more)


@auth_blueprint.post("/applications/<int:user_id>/decision")
@jwt_required()
def decide_application(user_id: int):
    admin = _admin_user()
    if admin is None:
        return jsonify(error="Administrator access is required."), 403

    payload = _json_object()
    decision = payload.get("decision") if payload is not None else None
    if not isinstance(decision, str) or decision not in {"APPROVE", "REJECT"}:
        return jsonify(error="Decision must be APPROVE or REJECT."), 400

    user = db.session.execute(
        db.select(User)
        .where(User.id == user_id)
        .with_for_update()
        .with_hint(User, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if user is None or user.role not in PENDING_ROLES:
        return jsonify(error="Application not found."), 404
    if user.approval_status != "PENDING":
        return jsonify(error="Application has already been reviewed."), 409

    restaurant = None
    if user.role == "RESTAURANT":
        restaurant = db.session.execute(
            db.select(Restaurant)
            .join(RestaurantUser, RestaurantUser.restaurant_id == Restaurant.id)
            .where(RestaurantUser.user_id == user.id)
        ).scalar_one_or_none()
        if restaurant is None:
            return jsonify(error="Restaurant application details are unavailable."), 409
    elif db.session.get(RiderProfile, user.id) is None:
        return jsonify(error="Rider application details are unavailable."), 409

    approved = decision == "APPROVE"
    user.approval_status = "APPROVED" if approved else "REJECTED"
    user.is_active = approved
    if restaurant is not None:
        restaurant.is_active = approved
        if approved:
            city = db.session.get(City, restaurant.city_id)
            if city is not None:
                city.is_active = True
    db.session.commit()
    return jsonify(
        user=user.to_public_dict(),
        approvalStatus=user.approval_status,
    )


@auth_blueprint.get("/me")
@jwt_required()
def current_session():
    user = current_user_from_token()
    if user is None:
        response = jsonify(error="The account is unavailable.")
        unset_jwt_cookies(response)
        return response, 401
    return jsonify(user=user.to_public_dict())


@auth_blueprint.post("/refresh")
@jwt_required(refresh=True)
def refresh_session():
    user = current_user_from_token()
    if user is None:
        response = jsonify(error="The account is unavailable.")
        unset_jwt_cookies(response)
        return response, 401

    revoked = _revoked_jwt_from_claims(get_jwt())
    if revoked is None:
        response = jsonify(error="The refresh token is no longer valid.")
        unset_jwt_cookies(response)
        return response, 401

    response = jsonify(user=user.to_public_dict())
    set_access_cookies(
        response,
        create_access_token(identity=str(user.id)),
        max_age=_cookie_max_age("JWT_ACCESS_TOKEN_EXPIRES"),
    )
    set_refresh_cookies(
        response,
        create_refresh_token(identity=str(user.id)),
        max_age=_cookie_max_age("JWT_REFRESH_TOKEN_EXPIRES"),
    )
    db.session.add(revoked)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        response = jsonify(error="The refresh token is no longer valid.")
        unset_jwt_cookies(response)
        return response, 401
    return response


@auth_blueprint.post("/logout")
def logout():
    access_csrf = request.cookies.get("csrf_access_token", "")
    refresh_csrf = request.cookies.get("csrf_refresh_token", "")
    provided_csrf = request.headers.get("X-CSRF-TOKEN", "")
    has_session_cookie = bool(
        request.cookies.get("access_token_cookie") or request.cookies.get("refresh_token_cookie")
    )
    has_valid_csrf = any(
        token and hmac.compare_digest(token, provided_csrf) for token in (access_csrf, refresh_csrf)
    )
    if not has_session_cookie or not has_valid_csrf:
        return jsonify(error="A valid CSRF token is required to log out."), 401
    revoked_tokens = [
        revoked
        for cookie_name in ("access_token_cookie", "refresh_token_cookie")
        if (revoked := _revoked_jwt_from_cookie(request.cookies.get(cookie_name))) is not None
    ]
    for revoked in revoked_tokens:
        if db.session.get(RevokedJWT, revoked.jti) is None:
            db.session.add(revoked)
    db.session.commit()
    response = jsonify(message="Logged out.")
    unset_jwt_cookies(response)
    return response
