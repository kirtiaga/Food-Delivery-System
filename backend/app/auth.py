import re
from datetime import timedelta
from typing import Any

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt_identity,
    jwt_required,
    set_access_cookies,
    set_refresh_cookies,
    unset_jwt_cookies,
)
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db
from .models import City, Restaurant, RestaurantUser, RiderProfile, User

auth_blueprint = Blueprint("auth", __name__)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PUBLIC_ROLES = {"CUSTOMER", "RESTAURANT", "RIDER"}
PENDING_ROLES = {"RESTAURANT", "RIDER"}
VEHICLE_TYPES = {"BICYCLE", "MOTORCYCLE", "SCOOTER"}


@auth_blueprint.after_request
def prevent_auth_response_caching(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def _json_object() -> dict[str, Any] | None:
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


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


def _admin_user() -> User | None:
    user = current_user_from_token()
    return user if user is not None and user.role == "ADMIN" else None


@auth_blueprint.post("/register")
def register():
    payload = _json_object()
    if payload is None:
        return jsonify(error="A JSON object is required."), 400

    full_name = payload.get("fullName")
    email = payload.get("email")
    password = payload.get("password")
    phone = payload.get("phone")
    role = payload.get("role", "CUSTOMER")

    if not isinstance(full_name, str) or not 1 <= len(full_name.strip()) <= 120:
        return jsonify(error="Full name must be between 1 and 120 characters."), 400
    if (
        not isinstance(email, str)
        or len(email.strip()) > 254
        or not EMAIL_PATTERN.fullmatch(email.strip())
    ):
        return jsonify(error="A valid email address is required."), 400
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        return jsonify(error="Password must be between 8 and 128 characters."), 400
    if phone is not None and (not isinstance(phone, str) or len(phone.strip()) > 20):
        return jsonify(error="Phone must be 20 characters or fewer."), 400
    if not isinstance(role, str) or role not in PUBLIC_ROLES:
        return jsonify(error="Choose Customer, Restaurant, or Rider registration."), 400
    if role in PENDING_ROLES and (not isinstance(phone, str) or not phone.strip()):
        return jsonify(error="A phone number is required for this application."), 400

    vehicle_type = payload.get("vehicleType")
    if role == "RIDER" and (not isinstance(vehicle_type, str) or vehicle_type not in VEHICLE_TYPES):
        return jsonify(error="Choose a supported rider vehicle type."), 400

    city = None
    city_is_new = False
    restaurant_name = payload.get("restaurantName")
    address_text = payload.get("addressText")
    city_name = payload.get("city")
    state_province = payload.get("stateProvince")
    if role == "RESTAURANT":
        if not isinstance(restaurant_name, str) or not 1 <= len(restaurant_name.strip()) <= 150:
            return jsonify(error="Restaurant name must be between 1 and 150 characters."), 400
        if not isinstance(address_text, str) or not 1 <= len(address_text.strip()) <= 500:
            return jsonify(error="Restaurant address must be between 1 and 500 characters."), 400
        if not isinstance(city_name, str) or not 1 <= len(city_name.strip()) <= 100:
            return jsonify(error="City must be between 1 and 100 characters."), 400
        if not isinstance(state_province, str) or not 1 <= len(state_province.strip()) <= 100:
            return jsonify(error="State or province must be between 1 and 100 characters."), 400
        city_name = city_name.strip()
        state_province = state_province.strip()
        city = db.session.execute(
            db.select(City).where(
                func.lower(City.name) == city_name.lower(),
                func.lower(City.state_province) == state_province.lower(),
                City.country_code == "IN",
            )
        ).scalar_one_or_none()
        if city is not None and not city.is_active:
            return jsonify(error="This city is not currently accepting applications."), 400
        if city is None:
            city = City(
                name=city_name,
                state_province=state_province,
                country_code="IN",
                is_active=True,
            )
            city_is_new = True

    normalized_email = email.strip().lower()
    existing_user = db.session.execute(
        db.select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()
    if existing_user is not None:
        return jsonify(error="An account with that email or phone already exists."), 409

    pending = role in PENDING_ROLES
    user = User(
        full_name=full_name.strip(),
        email=normalized_email,
        phone=phone.strip() or None if isinstance(phone, str) else None,
        password_hash=generate_password_hash(password),
        role=role,
        is_active=not pending,
        approval_status="PENDING" if pending else "APPROVED",
    )
    try:
        if city_is_new:
            db.session.add(city)
        db.session.add(user)
        db.session.flush()
        if role == "RIDER":
            db.session.add(RiderProfile(user_id=user.id, vehicle_type=vehicle_type))
        elif role == "RESTAURANT":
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

    users = db.session.execute(
        db.select(User)
        .where(
            User.approval_status == "PENDING",
            User.role.in_(PENDING_ROLES),
        )
        .order_by(User.created_at, User.id)
        .offset(offset)
        .limit(limit)
    ).scalars()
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

    return jsonify(applications=applications, limit=limit, offset=offset)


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

    user = db.session.get(User, user_id)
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

    response = jsonify(user=user.to_public_dict())
    set_access_cookies(
        response,
        create_access_token(identity=str(user.id)),
        max_age=_cookie_max_age("JWT_ACCESS_TOKEN_EXPIRES"),
    )
    return response


@auth_blueprint.post("/logout")
@jwt_required()
def logout():
    response = jsonify(message="Logged out.")
    unset_jwt_cookies(response)
    return response
