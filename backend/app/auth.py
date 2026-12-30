import hashlib
import hmac
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from flask import Blueprint, Response, current_app, g, jsonify, request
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
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased
from werkzeug.security import check_password_hash, generate_password_hash

from .city_services import get_or_create_city
from .email_service import queue_application_decision_email, queue_registration_email
from .extensions import db
from .models import (
    ApplicationReview,
    AuthRateLimit,
    City,
    PasswordResetToken,
    Restaurant,
    RestaurantUser,
    RevokedJWT,
    RiderProfile,
    RiderVerification,
    User,
)
from .tab_sessions import TAB_ID, tab_cookie_header
from .time_utils import utc_now
from .validation import is_valid_email

auth_blueprint = Blueprint("auth", __name__)
PUBLIC_ROLES = {"CUSTOMER", "RESTAURANT", "RIDER"}
PENDING_ROLES = {"RESTAURANT", "RIDER"}
VEHICLE_TYPES = {"BICYCLE", "MOTORCYCLE", "SCOOTER"}
FULL_NAME_MAX_LENGTH = 120
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


def password_error(password: object) -> str | None:
    if (
        not isinstance(password, str)
        or not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH
    ):
        return (
            f"Password must be between {PASSWORD_MIN_LENGTH} and "
            f"{PASSWORD_MAX_LENGTH} characters."
        )
    return None


PHONE_MAX_LENGTH = 20
RESTAURANT_NAME_MAX_LENGTH = 150
ADDRESS_MAX_LENGTH = 500
CITY_NAME_MAX_LENGTH = 100
STATE_PROVINCE_MAX_LENGTH = 100
AUTH_RATE_LIMITS = {
    "login": (5, 900),
    "register": (10, 3600),
    "forgot-password": (5, 900),
    "reset-password": (10, 900),
    "change-password": (5, 900),
}
SESSION_MAX_LIFETIME = timedelta(days=7)
REFRESH_REUSE_GRACE_PERIOD = timedelta(seconds=10)


def _commit_auth_rate_limit(endpoint: str, entry: AuthRateLimit) -> None:
    if endpoint == "login":
        # Read the stored timestamp because SQL Server rounds it to milliseconds.
        db.session.flush()
        db.session.refresh(entry, attribute_names=["window_started_at"])
        reservation = (entry.key, entry.window_started_at)
    db.session.commit()
    if endpoint == "login":
        g.login_rate_limit = reservation


def _release_successful_login_attempt() -> None:
    key, window_started_at = g.pop("login_rate_limit")
    # Remove only this request's reservation, preserving failures from other requests.
    db.session.execute(
        db.update(AuthRateLimit)
        .where(
            AuthRateLimit.key == key,
            AuthRateLimit.window_started_at == window_started_at,
            AuthRateLimit.request_count > 0,
        )
        .values(request_count=AuthRateLimit.request_count - 1)
        .execution_options(synchronize_session=False)
    )
    db.session.commit()


def _successful_login_response(user: User):
    response = _session_response(user)
    _release_successful_login_attempt()
    return response


def _auth_rate_limit(endpoint: str):
    configured_limits = current_app.config.get("AUTH_RATE_LIMITS", AUTH_RATE_LIMITS)
    limit, window_seconds = configured_limits.get(endpoint, AUTH_RATE_LIMITS[endpoint])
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
                entry = AuthRateLimit(
                    key=key,
                    window_started_at=now,
                    request_count=1,
                )
                db.session.add(entry)
                _commit_auth_rate_limit(endpoint, entry)
                return None

            if entry.window_started_at <= window_start or (
                endpoint == "login" and entry.request_count == 0
            ):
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
            _commit_auth_rate_limit(endpoint, entry)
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


def _session_response(
    user: User,
    status: int = 200,
    *,
    session: tuple[str, int] | None = None,
):
    now = datetime.now(UTC)
    is_new_session = session is None
    if session is None:
        session = (str(uuid.uuid4()), int((now + SESSION_MAX_LIFETIME).timestamp()))
    session_id, session_expires_at = session
    remaining = session_expires_at - int(now.timestamp())
    credential_version = user.credential_version or 0
    if not is_new_session:
        # A refresh must never upgrade a session to credentials created by a later reset.
        credential_version = get_jwt().get("credential_version", 0)
    claims = {
        "sid": session_id,
        "session_exp": session_expires_at,
        "credential_version": credential_version,
    }

    access_seconds = _cookie_max_age("JWT_ACCESS_TOKEN_EXPIRES")
    refresh_seconds = _cookie_max_age("JWT_REFRESH_TOKEN_EXPIRES")
    access_expires_at = min(int(now.timestamp()) + access_seconds, session_expires_at)
    refresh_expires_at = min(int(now.timestamp()) + refresh_seconds, session_expires_at)

    response = jsonify({"user": _session_user_data(user)})
    set_access_cookies(
        response,
        create_access_token(
            identity=str(user.id),
            additional_claims={**claims, "exp": access_expires_at},
        ),
        max_age=access_seconds if is_new_session else max(1, min(access_seconds, remaining)),
    )
    set_refresh_cookies(
        response,
        create_refresh_token(
            identity=str(user.id),
            additional_claims={**claims, "exp": refresh_expires_at},
        ),
        max_age=refresh_seconds if is_new_session else max(1, min(refresh_seconds, remaining)),
    )
    return response, status


def _is_rider_applicant(user: User) -> bool:
    return (
        user.role == "RIDER"
        and not user.is_active
        and user.approval_status in {"PENDING", "REJECTED"}
    )


def _session_user_data(user: User) -> dict:
    data = user.to_public_dict()
    if _is_rider_applicant(user):
        return {**data, "approvalStatus": user.approval_status}
    return data


def current_user_from_token() -> User | None:
    user = session_user_from_token()
    if user is None or not user.is_active or user.approval_status != "APPROVED":
        return None
    return user


def session_user_from_token() -> User | None:
    """Return an approved user or a rider restricted to application verification."""
    identity = get_jwt_identity()
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        return None

    user = db.session.get(User, user_id)
    if user is None:
        return None
    approved = user.is_active and user.approval_status == "APPROVED"
    if not approved and not _is_rider_applicant(user):
        return None
    version = get_jwt().get("credential_version", 0)
    if type(version) is not int or version != (user.credential_version or 0):
        return None
    return user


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


def _session_from_claims(claims: dict[str, Any]) -> tuple[str, int] | None:
    session_id = claims.get("sid")
    session_expires_at = claims.get("session_exp")
    if (
        not isinstance(session_id, str)
        or not session_id
        or len(session_id) > 36
        or not isinstance(session_expires_at, int)
        or isinstance(session_expires_at, bool)
    ):
        return None
    return session_id, session_expires_at


def _naive_utc(timestamp: float) -> datetime:
    return datetime.fromtimestamp(timestamp, UTC).replace(tzinfo=None)


def _family_revocation(session: tuple[str, int]) -> RevokedJWT:
    session_id, session_expires_at = session
    return RevokedJWT(jti=session_id, expires_at=_naive_utc(session_expires_at))


def _rotation_grace_key(jti: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"food-delivery:refresh-grace:{jti}"))


def _save_revocations(records: list[RevokedJWT]) -> None:
    values = {record.jti: record.expires_at for record in records}
    for attempt in range(2):
        try:
            for jti, expires_at in values.items():
                if db.session.get(RevokedJWT, jti, populate_existing=True) is None:
                    db.session.add(RevokedJWT(jti=jti, expires_at=expires_at))
            db.session.commit()
            return
        except IntegrityError:
            db.session.rollback()
            if attempt == 1:
                raise


def _refresh_error(message: str, *, clear_cookies: bool = False, concurrent: bool = False):
    payload = {"error": message}
    if concurrent:
        payload["code"] = "refresh_reused"
    response = jsonify(payload)
    if clear_cookies:
        unset_jwt_cookies(response)
    return response, 401


def _handle_refresh_reuse(claims: dict[str, Any]) -> bool:
    """Revoke the session family unless this is a recent duplicate refresh."""
    session = _session_from_claims(claims)
    if session is None:
        return False
    session_id, _ = session
    if db.session.get(RevokedJWT, session_id, populate_existing=True) is not None:
        return False
    grace = db.session.get(RevokedJWT, _rotation_grace_key(claims["jti"]), populate_existing=True)
    now = datetime.now(UTC).replace(tzinfo=None)
    if grace is not None and now < grace.expires_at:
        return True
    _save_revocations([_family_revocation(session)])
    return False


def is_token_revoked(claims: dict[str, Any]) -> bool:
    g.pop("refresh_reuse_grace", False)
    session = _session_from_claims(claims)
    # Tokens issued before session families require a new sign-in.
    if session is None:
        return True
    session_id, session_expires_at = session
    if datetime.now(UTC).timestamp() >= session_expires_at:
        return True

    jti = claims["jti"]
    revoked = set(
        db.session.execute(
            db.select(RevokedJWT.jti).where(RevokedJWT.jti.in_([jti, session_id]))
        ).scalars()
    )
    if not revoked:
        return _credentials_changed(claims)
    if claims.get("type") == "refresh" and jti in revoked and session_id not in revoked:
        g.refresh_reuse_grace = _handle_refresh_reuse(claims)
    return True


def _credentials_changed(claims: dict[str, Any]) -> bool:
    try:
        user_id = int(claims.get("sub"))
    except (TypeError, ValueError):
        return False
    version = claims.get("credential_version", 0)
    current_version = db.session.execute(
        db.select(User.credential_version).where(User.id == user_id)
    ).scalar_one_or_none()
    if current_version is None:
        return False
    return type(version) is not int or version != current_version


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
    password_message = password_error(password)
    if password_message is not None:
        return jsonify(error=password_message), 400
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
    if reapplication and not check_password_hash(existing_user.password_hash, password):
        reapplication = False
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
                verification = db.session.get(RiderVerification, user.id, populate_existing=True)
                if verification is not None:
                    verification.submitted_at = None
                    verification.revision += 1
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
        queue_registration_email(db.session(), user)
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
    if _is_rider_applicant(user):
        return _successful_login_response(user)
    if user.approval_status == "PENDING":
        return jsonify(error="Your application is awaiting admin approval."), 403
    if user.approval_status == "REJECTED":
        return jsonify(error="Your application was not approved."), 403
    if not user.is_active:
        return jsonify(error="Invalid email or password."), 401

    return _successful_login_response(user)


def _application_details(users: list[User]) -> list[dict[str, Any]]:
    from .rider_verification import verification_details
    from .time_utils import iso_utc

    reviews_by_user: dict[int, list[dict[str, Any]]] = {user.id: [] for user in users}
    if users:
        admin_alias = aliased(User)
        review_rows = db.session.execute(
            db.select(ApplicationReview, admin_alias.full_name)
            .join(admin_alias, admin_alias.id == ApplicationReview.admin_user_id)
            .where(ApplicationReview.user_id.in_(list(reviews_by_user)))
            .order_by(ApplicationReview.id.desc())
        ).all()
        for review, admin_name in review_rows:
            reviews_by_user[review.user_id].append(
                {
                    "id": review.id,
                    "decision": review.decision,
                    "reason": review.reason,
                    "reviewedAt": iso_utc(review.reviewed_at),
                    "reviewedBy": admin_name,
                    "aadhaarName": review.aadhaar_name,
                }
            )
    applications = []
    for user in users:
        application: dict[str, Any] = {
            "user": {**user.to_public_dict(), "phone": user.phone, "isActive": user.is_active},
            "status": user.approval_status,
            "createdAt": iso_utc(user.created_at),
            "review": (
                reviews_by_user[user.id][0]
                if user.approval_status != "PENDING" and reviews_by_user[user.id]
                else None
            ),
            "reviews": reviews_by_user[user.id],
        }
        if user.role == "RIDER":
            rider = db.session.get(RiderProfile, user.id)
            application["vehicleType"] = rider.vehicle_type if rider else None
            application["verification"] = verification_details(user)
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
                    "countryCode": city.country_code,
                    "isActive": restaurant.is_active,
                }
        applications.append(application)

    return applications


@auth_blueprint.get("/applications/<int:user_id>")
@jwt_required()
def application_detail(user_id: int):
    if _admin_user() is None:
        return jsonify(error="Administrator access is required."), 403
    user = db.session.get(User, user_id)
    if user is None or user.role not in PENDING_ROLES:
        return jsonify(error="Application not found."), 404
    return jsonify(application=_application_details([user])[0])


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

    status = request.args.get("status", "PENDING")
    role = request.args.get("role")
    if status not in {"PENDING", "APPROVED", "REJECTED"}:
        return jsonify(error="Choose a valid application status."), 400
    if role is not None and role not in PENDING_ROLES:
        return jsonify(error="Choose rider or restaurant applications."), 400

    query = db.select(User).where(
        User.approval_status == status,
        User.role.in_(PENDING_ROLES if role is None else {role}),
    )
    if status == "PENDING":
        query = query.order_by(User.created_at, User.id)
    else:
        last_review = (
            db.select(db.func.max(ApplicationReview.reviewed_at))
            .where(ApplicationReview.user_id == User.id)
            .correlate(User)
            .scalar_subquery()
        )
        query = query.order_by(
            db.func.coalesce(last_review, User.created_at).desc(), User.id.desc()
        )

    user_rows = db.session.execute(query.offset(offset).limit(limit + 1)).scalars().all()
    has_more = len(user_rows) > limit
    applications = _application_details(user_rows[:limit])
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

    from .rider_verification import verification_details
    from .time_utils import utc_now
    from .validation import utf16_length

    approved = decision == "APPROVE"
    reason = payload.get("reason")
    if reason is not None:
        if not isinstance(reason, str):
            db.session.rollback()
            return jsonify(error="Enter a valid reason for this decision."), 400
        reason = reason.strip()
        length = utf16_length(reason)
        if length is None or length > 500:
            db.session.rollback()
            return jsonify(error="The reason must be 500 characters or fewer."), 400
        reason = reason or None

    verification = None
    if user.role == "RIDER":
        verification = db.session.get(RiderVerification, user.id, populate_existing=True)
        if approved:
            if not verification_details(user)["complete"]:
                db.session.rollback()
                return (
                    jsonify(error="The rider must submit all required documents before approval."),
                    409,
                )
            if payload.get("identityVerified") is not True:
                db.session.rollback()
                return (
                    jsonify(error="Confirm that you verified the rider's identity and documents."),
                    400,
                )
        if verification is not None or "revision" in payload:
            current_revision = verification.revision if verification else 0
            if (
                type(payload.get("revision")) is not int
                or payload.get("revision") != current_revision
            ):
                db.session.rollback()
                return (
                    jsonify(error="This application has changed. Refresh and review it again."),
                    409,
                )

    db.session.add(
        ApplicationReview(
            user_id=user.id,
            admin_user_id=admin.id,
            decision="APPROVED" if approved else "REJECTED",
            reason=reason,
            aadhaar_name=verification.aadhaar_name if verification else None,
            reviewed_at=utc_now(),
        )
    )
    user.approval_status = "APPROVED" if approved else "REJECTED"
    user.is_active = approved
    if restaurant is not None:
        restaurant.is_active = approved
        if approved:
            city = db.session.get(City, restaurant.city_id)
            if city is not None:
                city.is_active = True
    queue_application_decision_email(db.session(), user, approved=approved, reason=reason)
    db.session.commit()
    return jsonify(
        user=user.to_public_dict(),
        approvalStatus=user.approval_status,
    )


@auth_blueprint.post("/change-password")
@jwt_required()
def change_password():
    rate_limit_error = _auth_rate_limit("change-password")
    if rate_limit_error is not None:
        return rate_limit_error

    user = session_user_from_token()
    if user is None:
        return jsonify(error="The account is unavailable."), 401

    payload = _json_object()
    if payload is None:
        return jsonify(error="A JSON object is required."), 400

    current_password = payload.get("currentPassword")
    new_password = payload.get("newPassword")
    if not isinstance(current_password, str) or not current_password:
        return jsonify(error="Current password is required."), 400
    password_message = password_error(new_password)
    if password_message is not None:
        return jsonify(error=password_message), 400
    try:
        current_password.encode("utf-8")
        new_password.encode("utf-8")
    except UnicodeEncodeError:
        return jsonify(error="The password change request contains invalid text."), 400

    locked_user = db.session.execute(
        db.select(User)
        .where(User.id == user.id)
        .with_hint(User, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if locked_user is None:
        db.session.rollback()
        return jsonify(error="The account is unavailable."), 401
    if not check_password_hash(locked_user.password_hash, current_password):
        db.session.rollback()
        return jsonify(error="Current password is incorrect."), 400
    if check_password_hash(locked_user.password_hash, new_password):
        db.session.rollback()
        return (
            jsonify(error="Choose a new password that is different from the current password."),
            400,
        )

    locked_user.password_hash = generate_password_hash(new_password)
    locked_user.credential_version = (locked_user.credential_version or 0) + 1
    db.session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == locked_user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=utc_now())
        .execution_options(synchronize_session=False)
    )
    db.session.commit()
    return _session_response(locked_user)


@auth_blueprint.get("/me")
@jwt_required()
def current_session():
    user = session_user_from_token()
    if user is None:
        response = jsonify(error="The account is unavailable.")
        unset_jwt_cookies(response)
        return response, 401
    return jsonify(user=_session_user_data(user))


@auth_blueprint.post("/refresh")
@jwt_required(refresh=True)
def refresh_session():
    user = session_user_from_token()
    if user is None:
        return _refresh_error("The account is unavailable.", clear_cookies=True)

    claims = get_jwt()
    revoked = _revoked_jwt_from_claims(claims)
    session = _session_from_claims(claims)
    now = datetime.now(UTC)
    if revoked is None or session is None or session[1] - int(now.timestamp()) < 1:
        return _refresh_error("The refresh token is no longer valid.")

    response, _ = _session_response(user, session=session)
    revoked.expires_at = _naive_utc(session[1])
    grace = RevokedJWT(
        jti=_rotation_grace_key(revoked.jti),
        expires_at=(now + REFRESH_REUSE_GRACE_PERIOD).replace(tzinfo=None),
    )
    db.session.add_all([revoked, grace])
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if db.session.get(RevokedJWT, claims["jti"], populate_existing=True) is None:
            raise
        concurrent = _handle_refresh_reuse(claims)
        return _refresh_error("The refresh token is no longer valid.", concurrent=concurrent)
    return response


@auth_blueprint.post("/migrate-tab")
def migrate_tab_session():
    """Move a pre-existing shared browser session into the tab that reloads it."""
    tab_id = request.headers.get("X-Auth-Tab", "")
    if not TAB_ID.fullmatch(tab_id) or request.environ.get("food_delivery.tab_id"):
        return jsonify(error="Invalid tab session."), 400

    access_csrf = request.cookies.get("csrf_access_token", "")
    refresh_csrf = request.cookies.get("csrf_refresh_token", "")
    provided_csrf = request.headers.get("X-CSRF-TOKEN", "")
    if not any(
        token and hmac.compare_digest(token, provided_csrf) for token in (access_csrf, refresh_csrf)
    ):
        return jsonify(error="A valid CSRF token is required."), 401

    legacy = Response()
    now = int(datetime.now(UTC).timestamp())
    for cookie_name, setter in (
        ("access_token_cookie", set_access_cookies),
        ("refresh_token_cookie", set_refresh_cookies),
    ):
        raw_token = request.cookies.get(cookie_name)
        if not raw_token:
            continue
        try:
            claims = decode_token(raw_token, allow_expired=True)
        except (InvalidTokenError, JWTDecodeError):
            continue
        remaining = int(claims.get("exp", 0)) - now
        if remaining > 0:
            setter(legacy, raw_token, max_age=remaining)

    response = jsonify(message="Session moved to this tab.")
    for header in legacy.headers.getlist("Set-Cookie"):
        response.headers.add("Set-Cookie", tab_cookie_header(header, tab_id))
    unset_jwt_cookies(response)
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
    revoked_tokens: list[RevokedJWT] = []
    for cookie_name in ("access_token_cookie", "refresh_token_cookie"):
        raw_token = request.cookies.get(cookie_name)
        if not raw_token:
            continue
        try:
            claims = decode_token(raw_token, allow_expired=True)
        except (InvalidTokenError, JWTDecodeError):
            continue
        revoked = _revoked_jwt_from_claims(claims)
        if revoked is not None:
            revoked_tokens.append(revoked)
        session = _session_from_claims(claims)
        if session is not None:
            revoked_tokens.append(_family_revocation(session))
    _save_revocations(revoked_tokens)
    response = jsonify(message="Logged out.")
    unset_jwt_cookies(response)
    return response
