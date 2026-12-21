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
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db
from .models import User

auth_blueprint = Blueprint("auth", __name__)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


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


def _current_user() -> User | None:
    identity = get_jwt_identity()
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        return None

    user = db.session.get(User, user_id)
    return user if user is not None and user.is_active else None


@auth_blueprint.post("/register")
def register():
    payload = _json_object()
    if payload is None:
        return jsonify(error="A JSON object is required."), 400

    full_name = payload.get("fullName")
    email = payload.get("email")
    password = payload.get("password")
    phone = payload.get("phone")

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

    normalized_email = email.strip().lower()
    existing_user = db.session.execute(
        db.select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()
    if existing_user is not None:
        return jsonify(error="An account with that email or phone already exists."), 409

    user = User(
        full_name=full_name.strip(),
        email=normalized_email,
        phone=phone.strip() or None if isinstance(phone, str) else None,
        password_hash=generate_password_hash(password),
        role="CUSTOMER",
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="An account with that email or phone already exists."), 409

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
    if user is None or not user.is_active or not check_password_hash(user.password_hash, password):
        return jsonify(error="Invalid email or password."), 401

    return _session_response(user)


@auth_blueprint.get("/me")
@jwt_required()
def current_session():
    user = _current_user()
    if user is None:
        response = jsonify(error="The account is unavailable.")
        unset_jwt_cookies(response)
        return response, 401
    return jsonify(user=user.to_public_dict())


@auth_blueprint.post("/refresh")
@jwt_required(refresh=True)
def refresh_session():
    user = _current_user()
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
