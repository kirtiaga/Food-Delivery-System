import os
from collections.abc import Mapping
from datetime import timedelta

from flask import Flask, g, jsonify, request

from .auth import auth_blueprint, is_token_revoked
from .batch_preview import batch_preview_blueprint
from .catalog import catalog_blueprint
from .commands import register_commands
from .customer_checkout import orders_blueprint
from .customer_orders import customer_orders_blueprint
from .extensions import db, jwt
from .google_maps import google_maps_blueprint
from .health import health_blueprint
from .notifications import notifications_blueprint
from .operations import (
    menu_items_blueprint,
    restaurant_operations_blueprint,
    restaurant_orders_blueprint,
)
from .ordering import ordering_blueprint
from .password_reset import password_reset_blueprint
from .payments import WEBHOOK_MAX_BYTES, payments_blueprint
from .rider import rider_blueprint
from .rider_verification import MAX_DOCUMENT_BYTES, verification_blueprint
from .tab_sessions import TabSessionMiddleware


def _secure_cookie_setting() -> bool:
    value = os.environ.get("JWT_COOKIE_SECURE", "true").strip().lower()
    if value not in {"1", "true", "yes", "0", "false", "no"}:
        raise RuntimeError("JWT_COOKIE_SECURE must be a boolean value.")
    return value in {"1", "true", "yes"}


def create_app(test_config: Mapping[str, object] | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JWT_SECRET_KEY=os.environ.get("JWT_SECRET_KEY"),
        JWT_TOKEN_LOCATION=["cookies"],
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=15),
        JWT_REFRESH_TOKEN_EXPIRES=timedelta(days=7),
        JWT_COOKIE_SECURE=_secure_cookie_setting(),
        JWT_COOKIE_HTTPONLY=True,
        JWT_COOKIE_SAMESITE="Lax",
        JWT_COOKIE_CSRF_PROTECT=True,
        JWT_CSRF_METHODS=["POST", "PUT", "PATCH", "DELETE"],
        JWT_ACCESS_COOKIE_PATH="/",
        JWT_REFRESH_COOKIE_PATH="/api/auth",
        JWT_ACCESS_CSRF_COOKIE_PATH="/",
        JWT_REFRESH_CSRF_COOKIE_PATH="/",
        MAX_CONTENT_LENGTH=16 * 1024,
        FRONTEND_URL=os.environ.get("FRONTEND_URL", "http://localhost:5173"),
        SMTP_HOST=os.environ.get("SMTP_HOST", ""),
        SMTP_PORT=os.environ.get("SMTP_PORT", "587"),
        SMTP_USERNAME=os.environ.get("SMTP_USERNAME", ""),
        SMTP_PASSWORD=os.environ.get("SMTP_PASSWORD", ""),
        SMTP_FROM=os.environ.get("SMTP_FROM", ""),
        SMTP_SECURITY=os.environ.get("SMTP_SECURITY", "starttls"),
        GEOCODING_URL=os.environ.get("GEOCODING_URL", "https://nominatim.openstreetmap.org/search"),
        GOOGLE_MAPS_SERVER_API_KEY=os.environ.get("GOOGLE_MAPS_SERVER_API_KEY", ""),
        GOOGLE_MAPS_BROWSER_API_KEY=os.environ.get("GOOGLE_MAPS_BROWSER_API_KEY", ""),
        STRIPE_SECRET_KEY=os.environ.get("STRIPE_SECRET_KEY", ""),
        STRIPE_WEBHOOK_SECRET=os.environ.get("STRIPE_WEBHOOK_SECRET", ""),
        ONLINE_PAYMENT_TIMEOUT_MINUTES=os.environ.get("ONLINE_PAYMENT_TIMEOUT_MINUTES", "30"),
    )

    if test_config is not None:
        app.config.from_mapping(test_config)

    from .payment_expiry import payment_timeout_minutes

    with app.app_context():
        app.config["ONLINE_PAYMENT_TIMEOUT_MINUTES"] = payment_timeout_minutes()

    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("Set DATABASE_URL before creating the Flask application.")
    if not app.config.get("JWT_SECRET_KEY"):
        raise RuntimeError("Set JWT_SECRET_KEY before creating the Flask application.")
    jwt_secret = app.config["JWT_SECRET_KEY"]
    if (
        not isinstance(jwt_secret, str)
        or len(jwt_secret) < 32
        or jwt_secret == "replace-with-a-unique-random-secret"
    ):
        raise RuntimeError("JWT_SECRET_KEY must be a unique secret of at least 32 characters.")

    db.init_app(app)
    jwt.init_app(app)

    @jwt.token_in_blocklist_loader
    def is_revoked(_jwt_header, jwt_payload):
        return is_token_revoked(jwt_payload)

    @jwt.revoked_token_loader
    def revoked_token_response(_jwt_header, _jwt_payload):
        # A late rejected request must not erase cookies issued by another refresh.
        payload = {"error": "The token is no longer valid."}
        if g.pop("refresh_reuse_grace", False):
            payload["code"] = "refresh_reused"
        return jsonify(payload), 401

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.before_request
    def allow_stripe_webhook_body():
        if request.endpoint == "payments.stripe_webhook":
            request.max_content_length = WEBHOOK_MAX_BYTES
        elif request.endpoint == "verification.upload_document":
            request.max_content_length = MAX_DOCUMENT_BYTES

    app.wsgi_app = TabSessionMiddleware(app.wsgi_app)  # type: ignore[method-assign]

    register_commands(app)
    app.register_blueprint(password_reset_blueprint, url_prefix="/api/auth")
    app.register_blueprint(notifications_blueprint, url_prefix="/api/notifications")
    app.register_blueprint(payments_blueprint, url_prefix="/api")
    app.register_blueprint(batch_preview_blueprint, url_prefix="/api/batches")
    app.register_blueprint(menu_items_blueprint, url_prefix="/api/menu-items")
    app.register_blueprint(auth_blueprint, url_prefix="/api/auth")
    app.register_blueprint(catalog_blueprint, url_prefix="/api/restaurants")
    app.register_blueprint(ordering_blueprint, url_prefix="/api/customer")
    app.register_blueprint(orders_blueprint, url_prefix="/api/orders")
    app.register_blueprint(customer_orders_blueprint, url_prefix="/api/orders")
    app.register_blueprint(restaurant_operations_blueprint, url_prefix="/api/restaurant")
    app.register_blueprint(restaurant_orders_blueprint, url_prefix="/api/orders")
    app.register_blueprint(rider_blueprint, url_prefix="/api")
    app.register_blueprint(verification_blueprint, url_prefix="/api/verification")
    app.register_blueprint(google_maps_blueprint, url_prefix="/api/customer")
    app.register_blueprint(health_blueprint)
    return app
