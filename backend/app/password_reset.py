import hashlib
import secrets
import smtplib
import ssl
import threading
from datetime import timedelta
from email.message import EmailMessage
from urllib.parse import quote

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import update
from werkzeug.security import generate_password_hash

from .auth import (
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    _auth_rate_limit,
    _json_object,
)
from .extensions import db
from .models import PasswordResetToken, User
from .time_utils import utc_now
from .validation import is_valid_email

password_reset_blueprint = Blueprint("password_reset", __name__)
RESET_TOKEN_LIFETIME = timedelta(minutes=30)
GENERIC_MESSAGE = (
    "If an account exists for that email address, a password reset link has been sent."
)
INVALID_TOKEN_MESSAGE = "The password reset link is invalid or has expired."


def _smtp_settings() -> dict | None:
    config = current_app.config
    host = str(config.get("SMTP_HOST") or "").strip()
    sender = str(config.get("SMTP_FROM") or "").strip()
    username = str(config.get("SMTP_USERNAME") or "")
    password = str(config.get("SMTP_PASSWORD") or "")
    security = str(config.get("SMTP_SECURITY") or "starttls").strip().lower()
    try:
        port = int(config.get("SMTP_PORT") or 587)
    except (TypeError, ValueError):
        return None
    if (
        not host
        or not sender
        or not 1 <= port <= 65535
        or security not in {"starttls", "ssl", "none"}
        or bool(username) != bool(password)
        or "\r" in sender
        or "\n" in sender
    ):
        return None
    return {
        "host": host,
        "port": port,
        "sender": sender,
        "username": username,
        "password": password,
        "security": security,
    }


def frontend_url() -> str:
    return str(current_app.config.get("FRONTEND_URL") or "http://localhost:5173").rstrip("/")


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def send_reset_email(settings: dict, recipient: str, link: str) -> None:
    message = EmailMessage()
    message["Subject"] = "Reset your Food Delivery password"
    message["From"] = settings["sender"]
    message["To"] = recipient
    message.set_content(
        "Use the following link to reset your password. "
        "This link expires in 30 minutes and can be used only once.\n\n"
        f"{link}\n\n"
        "If you did not request a password reset, you can ignore this email.\n"
    )
    context = ssl.create_default_context()
    if settings["security"] == "ssl":
        connection = smtplib.SMTP_SSL(
            settings["host"], settings["port"], timeout=15, context=context
        )
    else:
        connection = smtplib.SMTP(settings["host"], settings["port"], timeout=15)
    with connection as server:
        if settings["security"] == "starttls":
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
        if settings["username"]:
            server.login(settings["username"], settings["password"])
        server.send_message(message)


def _dispatch_email(settings: dict, recipient: str, link: str) -> None:
    app = current_app._get_current_object()

    def deliver() -> None:
        try:
            send_reset_email(settings, recipient, link)
        except (smtplib.SMTPException, OSError, ValueError) as error:
            # Exception messages from mail servers may contain addresses or message content.
            app.logger.error("Password reset email could not be sent (%s).", type(error).__name__)

    if app.config.get("PASSWORD_RESET_EMAIL_ASYNC", not app.testing):
        threading.Thread(target=deliver, name="password-reset-email", daemon=True).start()
    else:
        deliver()


@password_reset_blueprint.after_request
def prevent_caching(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@password_reset_blueprint.post("/forgot-password")
def forgot_password():
    rate_limit_error = _auth_rate_limit("forgot-password")
    if rate_limit_error is not None:
        return rate_limit_error
    settings = _smtp_settings()
    if settings is None:
        return (
            jsonify(
                error="Password reset is currently unavailable because email is not configured."
            ),
            503,
        )
    payload = _json_object()
    if payload is None:
        return jsonify(error="A JSON object is required."), 400
    email = payload.get("email")
    if not isinstance(email, str) or not is_valid_email(email.strip()):
        return jsonify(error="A valid email address is required."), 400

    user = db.session.execute(
        db.select(User)
        .where(User.email == email.strip().lower())
        .with_hint(User, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    token = secrets.token_urlsafe(32)
    if user is None:
        db.session.rollback()
        return jsonify(message=GENERIC_MESSAGE), 200

    now = utc_now()
    db.session.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
    db.session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=_hash_token(token),
            created_at=now,
            expires_at=now + RESET_TOKEN_LIFETIME,
        )
    )
    recipient = user.email
    db.session.commit()
    link = f"{frontend_url()}/reset-password#token={quote(token, safe='')}"
    _dispatch_email(settings, recipient, link)
    return jsonify(message=GENERIC_MESSAGE), 200


@password_reset_blueprint.post("/reset-password")
def reset_password():
    rate_limit_error = _auth_rate_limit("reset-password")
    if rate_limit_error is not None:
        return rate_limit_error
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required."), 400
    token = payload.get("token")
    password = payload.get("password")
    if not isinstance(token, str) or not token or len(token) > 256:
        return jsonify(error=INVALID_TOKEN_MESSAGE), 400
    if (
        not isinstance(password, str)
        or not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH
    ):
        return jsonify(error="Password must be between 8 and 128 characters."), 400
    try:
        token_hash = _hash_token(token)
        password.encode("utf-8")
    except UnicodeEncodeError:
        return jsonify(error="The password reset request contains invalid text."), 400

    user_id = db.session.execute(
        db.select(PasswordResetToken.user_id).where(PasswordResetToken.token_hash == token_hash)
    ).scalar_one_or_none()
    if user_id is None:
        return jsonify(error=INVALID_TOKEN_MESSAGE), 400

    # Lock the user first, in the same order as requesting a reset.
    user = db.session.execute(
        db.select(User)
        .where(User.id == user_id)
        .with_hint(User, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if user is None:
        db.session.rollback()
        return jsonify(error=INVALID_TOKEN_MESSAGE), 400

    now = utc_now()
    consumed = db.session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )
    if consumed.rowcount != 1:
        db.session.rollback()
        return jsonify(error=INVALID_TOKEN_MESSAGE), 400

    user.password_hash = generate_password_hash(password)
    user.credential_version = (user.credential_version or 0) + 1
    db.session.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )
    db.session.commit()
    return jsonify(message="Your password has been reset. Sign in with your new password."), 200
