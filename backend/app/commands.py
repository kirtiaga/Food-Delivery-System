from datetime import UTC, datetime, timedelta

import click
from flask import current_app
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import generate_password_hash

from .auth import AUTH_RATE_LIMITS
from .extensions import db
from .models import AuthRateLimit, RevokedJWT, User
from .trip_matching import close_expired_saver_trips as close_expired_saver_trips_service
from .validation import is_valid_email


def purge_expired_auth_rate_limits() -> int:
    limits = current_app.config.get("AUTH_RATE_LIMITS", AUTH_RATE_LIMITS)
    max_window_seconds = max(window_seconds for _, window_seconds in limits.values())
    cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=max_window_seconds)
    result = db.session.execute(
        db.delete(AuthRateLimit).where(AuthRateLimit.window_started_at <= cutoff)
    )
    db.session.commit()
    return result.rowcount or 0


def purge_expired_revoked_jwts() -> int:
    now = datetime.now(UTC).replace(tzinfo=None)
    result = db.session.execute(db.delete(RevokedJWT).where(RevokedJWT.expires_at <= now))
    db.session.commit()
    return result.rowcount or 0


def close_expired_saver_trips() -> int:
    try:
        closed_count = close_expired_saver_trips_service()
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise
    return closed_count


def register_commands(app):
    @app.cli.command("purge-expired-auth-rate-limits")
    def purge_expired_auth_rate_limits_command():
        """Remove authentication throttle rows outside their configured window."""
        count = purge_expired_auth_rate_limits()
        click.echo(f"Purged {count} expired authentication rate-limit row(s).")

    @app.cli.command("purge-expired-revoked-jwts")
    def purge_expired_revoked_jwts_command():
        """Remove JWT revocation records after their tokens expire."""
        count = purge_expired_revoked_jwts()
        click.echo(f"Purged {count} expired JWT revocation records.")

    @app.cli.command("create-admin")
    def create_admin():
        """Provision an administrator; this command is not exposed over HTTP."""
        full_name = click.prompt("Administrator full name").strip()
        email = click.prompt("Administrator email").strip().lower()
        password = click.prompt(
            "Administrator password",
            hide_input=True,
            confirmation_prompt=True,
        )

        if not 1 <= len(full_name) <= 120:
            raise click.ClickException("Full name must be between 1 and 120 characters.")
        if not is_valid_email(email):
            raise click.ClickException("Enter a valid email address.")
        if not 12 <= len(password) <= 128:
            raise click.ClickException("Password must be between 12 and 128 characters.")
        if db.session.execute(db.select(User).where(User.email == email)).scalar_one_or_none():
            raise click.ClickException("An account with that email already exists.")

        admin = User(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash(password),
            role="ADMIN",
            is_active=True,
            approval_status="APPROVED",
        )
        db.session.add(admin)
        try:
            db.session.commit()
        except IntegrityError as error:
            db.session.rollback()
            raise click.ClickException(
                "The administrator could not be created; verify the email and database constraints."
            ) from error

        click.echo(f"Administrator {email} was provisioned.")

    @app.cli.command("close-expired-saver-trips")
    def close_expired_saver_trips_command():
        """Close expired open Saver trips; invoke from an external scheduler."""
        try:
            closed_count = close_expired_saver_trips()
        except SQLAlchemyError as error:
            raise click.ClickException("Expired Saver trips could not be closed.") from error

        click.echo(f"Closed {closed_count} expired Saver trip(s).")

    from .email_outbox import purge_notification_emails, retry_notification_emails
    from .geocoding_store import purge_geocoding_cache
    from .payment_expiry import cancel_expired_online_orders, retry_cancelled_order_refunds
    from .payments import PaymentProviderError

    maintenance = (
        ("cancel-expired-online-orders", cancel_expired_online_orders),
        ("retry-cancelled-order-refunds", retry_cancelled_order_refunds),
        ("retry-notification-emails", retry_notification_emails),
        ("purge-notification-emails", purge_notification_emails),
        ("purge-expired-geocoding-cache", purge_geocoding_cache),
    )

    def make_command(name, task):
        @app.cli.command(name, help=f"Run the {name} maintenance task.")
        def command():
            try:
                count = task()
            except (SQLAlchemyError, PaymentProviderError) as error:
                db.session.rollback()
                raise click.ClickException(f"{name} could not be completed.") from error
            click.echo(f"{name}: processed {count} record(s).")

    for name, task in maintenance:
        make_command(name, task)
